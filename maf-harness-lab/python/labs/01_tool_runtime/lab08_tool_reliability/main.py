# Lab08 Tool Execution Reliability
# 目标：让工具执行可靠——超时、重试、熔断、幂等、执行记录、错误恢复
# 原则：Failure is expected。真实环境必然有 DB 超时/MCP 不可用/重复调用，
#       harness 必须把这些变成"可控的失败"而不是崩溃
# 组件：shared.pipeline（timeout/retry/circuit breaker/idempotency）
# 运行：uv run labs/01_tool_runtime/lab08_tool_reliability/main.py
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from shared.pipeline import CircuitBreaker, ToolPipeline  # noqa: E402
from shared.registry import ToolRegistry, ToolSpec  # noqa: E402
from shared.tools import always_fails, flaky_tool, slow_tool  # noqa: E402


async def main():
    reg = ToolRegistry()
    reg.register(ToolSpec(name="flaky", fn=flaky_tool, category="mcp", description="前 2 次失败"))
    reg.register(ToolSpec(name="slow", fn=slow_tool, category="database", description="慢查询 3s"))
    reg.register(ToolSpec(name="stock_write", fn=lambda material, delta: {"ok": True, "data": f"{material}+{delta}"},
                          category="database", description="库存写操作（演示幂等）"))

    breaker = CircuitBreaker(threshold=3, cooldown=1.0)
    pipe = ToolPipeline(reg, timeout=1.0, max_retries=3, backoff=0.05, breaker=breaker)

    print("[1] 重试：flaky 前 2 次超时，第 3 次成功")
    r = await pipe.invoke("flaky", {"fail_times": 2})
    print(f"    code={r.code} attempts={r.attempts} data={r.data}")

    print("\n[2] 超时：slow(3s) 超过 1s 预算 → TIMEOUT，不无限等待")
    r = await pipe.invoke("slow", {"seconds": 3.0})
    print(f"    code={r.code} message={r.message}")

    print("\n[3] 幂等：同一 idempotency_key 重复提交不重复执行")
    r1 = await pipe.invoke("stock_write", {"material": "轴承6205", "delta": 10}, idempotent=True)
    r2 = await pipe.invoke("stock_write", {"material": "轴承6205", "delta": 10}, idempotent=True)
    print(f"    第一次 code={r1.code}，第二次 code={r2.code}（IDEMPOTENT_HIT=未重复执行）")

    print("\n[4] 熔断：连续失败 3 次后 CIRCUIT_OPEN，冷却后半开恢复")
    pipe.max_retries = 0
    for i in range(4):
        r = await pipe.invoke("flaky", {"name": "dead-mcp", "fail_times": 99})
        print(f"    第{i + 1}次 code={r.code} breaker={breaker.state}")
    await asyncio.sleep(breaker.cooldown)
    print(f"    冷却 {breaker.cooldown}s 后 state={breaker.state}（半开，放行探测）")

    print("\n[5] 不可重试错误：参数级失败立即返回，不浪费重试")
    reg.register(ToolSpec(name="bad", fn=always_fails, category="custom"))
    r = await pipe.invoke("bad", {"reason": "参数错误"})
    print(f"    code={r.code} attempts={r.attempts} message={r.message}")

    print("\n[执行记录]（Execution Record 可用于故障复盘）")
    for r in pipe.log:
        print(f"    {r.tool:<12s} code={r.code:<16s} attempts={r.attempts} {r.duration_ms:7.1f}ms")


if __name__ == "__main__":
    asyncio.run(main())
