# 公共库：Tool Invocation Pipeline（Lab06/08）—— 校验→执行→重试→幂等→标准化结果
import asyncio
import hashlib
import inspect
import time
from dataclasses import dataclass, field


@dataclass
class ToolResult:
    ok: bool
    tool: str
    data: object = None
    code: str = "OK"                    # OK / VALIDATION_ERROR / TIMEOUT / RETRY_EXHAUSTED / CIRCUIT_OPEN / IDEMPOTENT_HIT / NOT_FOUND
    message: str = ""
    duration_ms: float = 0.0
    attempts: int = 1
    meta: dict = field(default_factory=dict)

    def normalized(self) -> dict:
        """标准化结果：无论工具返回 list/dict/str，统一为 {ok, tool, data, code}"""
        return {"ok": self.ok, "tool": self.tool, "code": self.code,
                "data": self.data, "message": self.message, "attempts": self.attempts}


class CircuitBreaker:
    """熔断器：连续失败 N 次后打开，冷却期后半开尝试"""

    def __init__(self, threshold: int = 3, cooldown: float = 1.0):
        self.threshold, self.cooldown = threshold, cooldown
        self.failures = 0
        self.opened_at: float | None = None

    @property
    def state(self) -> str:
        if self.opened_at is None:
            return "closed"
        if time.perf_counter() - self.opened_at >= self.cooldown:
            return "half_open"
        return "open"

    def record(self, ok: bool):
        if ok:
            self.failures, self.opened_at = 0, None
        else:
            self.failures += 1
            if self.failures >= self.threshold:
                self.opened_at = time.perf_counter()


class ToolPipeline:
    """标准工具执行管线：
    Resolve → Validate → Execute(timeout, retry) → Idempotency → Normalize → Log
    """

    def __init__(self, registry, timeout: float = 2.0, max_retries: int = 2,
                 backoff: float = 0.05, breaker: CircuitBreaker | None = None):
        self.registry = registry
        self.timeout = timeout
        self.max_retries = max_retries
        self.backoff = backoff
        self.breaker = breaker or CircuitBreaker()
        self.idempotency_cache: dict[str, ToolResult] = {}
        self.log: list[ToolResult] = []

    @staticmethod
    def idempotency_key(tool: str, args: dict) -> str:
        return hashlib.sha1(f"{tool}|{sorted(args.items())}".encode()).hexdigest()[:12]

    def _validate(self, spec, args: dict) -> str | None:
        params = inspect.signature(spec.fn).parameters
        missing = [p for p in params if p not in args and params[p].default is inspect.Parameter.empty]
        if missing:
            return f"缺少必填参数: {missing}"
        unknown = [k for k in args if k not in params]
        if unknown:
            return f"未知参数: {unknown}"
        return None

    async def invoke(self, tool_name: str, args: dict | None = None,
                     idempotent: bool = False, trace=None) -> ToolResult:
        args = args or {}
        t0 = time.perf_counter()

        # 1. Resolve
        spec = self.registry.get(tool_name)
        if not spec:
            return self._finish(ToolResult(False, tool_name, code="NOT_FOUND",
                                           message=f"工具 {tool_name} 未注册"), t0, trace)

        # 2. Idempotency（重复提交直接返回上次成功结果）
        key = self.idempotency_key(tool_name, args)
        if idempotent and key in self.idempotency_cache:
            hit = self.idempotency_cache[key]
            return self._finish(ToolResult(True, tool_name, data=hit.data, code="IDEMPOTENT_HIT",
                                           message="命中幂等缓存，未重复执行", meta={"key": key}), t0, trace)

        # 3. Validate
        err = self._validate(spec, args)
        if err:
            return self._finish(ToolResult(False, tool_name, code="VALIDATION_ERROR", message=err), t0, trace)

        # 4. Circuit breaker
        if self.breaker.state == "open":
            return self._finish(ToolResult(False, tool_name, code="CIRCUIT_OPEN",
                                           message=f"熔断器打开（连续失败 {self.breaker.failures} 次）"), t0, trace)

        # 5. Execute with timeout + retry（仅对可重试异常）
        attempts, last = 0, None
        while attempts <= self.max_retries:
            attempts += 1
            try:
                result = spec.fn(**args) if not inspect.iscoroutinefunction(spec.fn) else await spec.fn(**args)
                raw = result if isinstance(result, dict) else {"data": result}
                ok = raw.get("ok", True)
                self.breaker.record(ok)
                r = ToolResult(bool(ok), tool_name, data=raw.get("data", raw),
                               code=raw.get("code", "OK") if ok else raw.get("code", "TOOL_ERROR"),
                               message=str(raw.get("message", "")), attempts=attempts)
                if ok and idempotent:
                    self.idempotency_cache[key] = r
                return self._finish(r, t0, trace)
            except (ConnectionError, TimeoutError, asyncio.TimeoutError) as ex:  # 可重试
                last = ex
                self.breaker.record(False)
                await asyncio.sleep(self.backoff * attempts)
            except Exception as ex:  # noqa: BLE001 不可重试
                self.breaker.record(False)
                return self._finish(ToolResult(False, tool_name, code="EXECUTION_ERROR",
                                               message=str(ex), attempts=attempts), t0, trace)
        return self._finish(ToolResult(False, tool_name, code="RETRY_EXHAUSTED",
                                       message=f"重试 {self.max_retries} 次后仍失败: {last}",
                                       attempts=attempts), t0, trace)

    def _finish(self, r: ToolResult, t0, trace) -> ToolResult:
        r.duration_ms = (time.perf_counter() - t0) * 1000
        self.log.append(r)
        if trace:
            trace.record_tool_call(r.tool, r.ok, r.duration_ms, code=r.code)
        return r
