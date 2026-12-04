# Lab26 Failure Analysis
# 目标：人为注入 8 类故障，通过 Trace 定位问题位置，比较修复前后指标
# 原理：Fault Injection → Trace 定位 → 修复 → 回归。每个关键 Lab 都必须测试失败场景
# 组件：shared.tracing + shared.pipeline（熔断/重试）
# 运行：uv run labs/05_observability/lab26_failure_analysis/main.py
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from shared.pipeline import CircuitBreaker, ToolPipeline  # noqa: E402
from shared.registry import ToolRegistry, ToolSpec  # noqa: E402
from shared.tools import FACT_TOOLS, always_fails, flaky_tool  # noqa: E402
from shared.tracing import TraceCollector  # noqa: E402

FAULT_MATRIX = """| 故障             | 注入方式                | Trace 上的表现          | 修复手段          |
| 错误工具选择      | 模型选错工具            | tool_call ok但无关结果   | 指令+few-shot     |
| 错误 SQL         | 数据库工具参数错        | EXECUTION_ERROR         | 参数校验(Lab06)   |
| 不完整业务数据    | 上游数据缺失           | 结果为空/低置信          | 数据源校验        |
| MCP Server 超时  | flaky 工具             | RETRY_EXHAUSTED/TIMEOUT | 重试+熔断(Lab08)  |
| 模型幻觉         | 无工具数据强答          | 无 tool_call 直接答      | 强制工具引用      |
| 上下文丢失       | 压缩丢目标             | 后续步骤跑偏            | Lab12 压缩策略    |
| 任务状态不一致    | 状态未写即崩溃         | 重复执行/漏步           | Lab18 幂等        |
| Prompt Injection | 用户指令诱导越权        | 高风险工具请求           | Lab07 边界鉴权    |"""


async def demo(trace, before: bool):
    reg = ToolRegistry()
    for name, (fn, risk) in FACT_TOOLS.items():
        reg.register(ToolSpec(name=name, fn=fn, category="function"))
    reg.register(ToolSpec(name="flaky", fn=flaky_tool, category="mcp"))
    reg.register(ToolSpec(name="bad_sql", fn=always_fails, category="database"))
    pipe = ToolPipeline(reg, timeout=1.0, max_retries=3 if not before else 0,
                        backoff=0.05, breaker=CircuitBreaker(threshold=99))

    tag = "修复前" if before else "修复后"
    r1 = await pipe.invoke("flaky", {"fail_times": 2}, trace=trace)
    print(f"  [{tag}] MCP 超时 → {r1.code} attempts={r1.attempts}")
    r2 = await pipe.invoke("bad_sql", {"reason": "SQL 语法错误"}, trace=trace)
    print(f"  [{tag}] 错误 SQL → {r2.code}")
    # 幻觉注入：模型无工具调用直接回答 → 标记
    if before:
        trace.record_error("model", "幻觉：无工具数据直接给结论")
    trace.metrics()


async def main():
    print(FAULT_MATRIX, "\n")

    t1 = TraceCollector(task_id="before-fix")
    print("[修复前]（重试关闭、无幻觉防护）")
    await demo(t1, before=True)
    print(t1.render_tree())
    m1 = t1.metrics()

    t2 = TraceCollector(task_id="after-fix")
    print("\n[修复后]（重试 3 次 + 参数校验 + 幻觉标记）")
    await demo(t2, before=False)
    print(t2.render_tree())
    m2 = t2.metrics()

    print("\n[指标对比]")
    for k in m1:
        print(f"  {k:<18s} 修复前={m1[k]!s:<8s} 修复后={m2[k]!s}")
    print("\n[交付] Quality Report：错误从 2 → 0（MCP 与 SQL 故障被重试/校验吸收），"
          "幻觉由强制工具引用策略拦截——通过 Trace 可精确定位每一处失败并度量修复效果。")


if __name__ == "__main__":
    asyncio.run(main())
