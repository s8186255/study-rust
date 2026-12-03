# 公共库：轻量追踪与指标（Lab02/23/24/26 的 Trace System / Metrics 基础）
import json
import time
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class Span:
    name: str
    kind: str = "step"  # task / run / model / tool / context
    attrs: dict = field(default_factory=dict)
    t0: float = field(default_factory=time.perf_counter)
    t1: float | None = None
    error: str | None = None
    children: list["Span"] = field(default_factory=list)

    @property
    def duration_ms(self) -> float:
        return ((self.t1 or time.perf_counter()) - self.t0) * 1000

    def end(self) -> "Span":
        self.t1 = time.perf_counter()
        return self

    def to_dict(self) -> dict:
        return {
            "name": self.name, "kind": self.kind, "attrs": self.attrs,
            "duration_ms": round(self.duration_ms, 1), "error": self.error,
            "children": [c.to_dict() for c in self.children],
        }


class TraceCollector:
    """统一 Trace：Task → Agent Run → Model Call / Tool Call 的 span 树 + 汇总指标"""

    def __init__(self, task_id: str = "task-001", agent_id: str = "agent"):
        self.task_id = task_id
        self.agent_id = agent_id
        self.spans: list[Span] = []
        self.model_calls = 0
        self.tool_calls = 0
        self.tool_failures = 0
        self.tokens_in = 0
        self.tokens_out = 0
        self.errors: list[str] = []

    def span(self, name: str, kind: str = "step", **attrs) -> Span:
        s = Span(name=name, kind=kind, attrs=attrs)
        self.spans.append(s)
        return s

    def record_model_call(self, tokens_in: int = 0, tokens_out: int = 0, duration_ms: float = 0.0, **attrs):
        self.model_calls += 1
        self.tokens_in += tokens_in
        self.tokens_out += tokens_out
        self.span(f"model_call#{self.model_calls}", kind="model", tokens_in=tokens_in, tokens_out=tokens_out,
                  duration_ms=round(duration_ms, 1), **attrs)

    def record_tool_call(self, tool: str, ok: bool, duration_ms: float = 0.0, **attrs):
        self.tool_calls += 1
        if not ok:
            self.tool_failures += 1
        self.span(f"tool_call#{self.tool_calls}:{tool}", kind="tool", ok=ok,
                  duration_ms=round(duration_ms, 1), **attrs)

    def record_error(self, where: str, message: str):
        self.errors.append(f"{where}: {message}")

    # ---- 汇总 ----
    def metrics(self) -> dict:
        total = sum(s.duration_ms for s in self.spans)
        model_time = sum(s.duration_ms for s in self.spans if s.kind == "model")
        tool_time = sum(s.duration_ms for s in self.spans if s.kind == "tool")
        return {
            "model_calls": self.model_calls,
            "tool_calls": self.tool_calls,
            "tool_success_rate": round(1 - self.tool_failures / self.tool_calls, 3) if self.tool_calls else 1.0,
            "tokens_total": self.tokens_in + self.tokens_out,
            "total_ms": round(total, 1),
            "model_ms": round(model_time, 1),
            "tool_ms": round(tool_time, 1),
            "errors": len(self.errors),
        }

    def render_tree(self) -> str:
        lines = [f"TRACE {self.task_id} (agent={self.agent_id})"]
        for s in self.spans:
            flag = " !ERR" if s.error or s.attrs.get("ok") is False else ""
            attrs = " ".join(f"{k}={v}" for k, v in s.attrs.items())
            lines.append(f"  [{s.kind:7s}] {s.name:<38s} {s.duration_ms:8.1f}ms  {attrs}{flag}")
        return "\n".join(lines)

    def save(self, path: str | Path):
        Path(path).write_text(json.dumps({
            "task_id": self.task_id, "agent_id": self.agent_id,
            "metrics": self.metrics(),
            "spans": [s.to_dict() for s in self.spans],
        }, ensure_ascii=False, indent=2), encoding="utf-8")
