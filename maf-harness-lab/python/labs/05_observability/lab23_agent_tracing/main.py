# Lab23 Agent Tracing
# 目标：建立统一 Trace：Task→Run→ContextAssembly→ModelCall→ToolCall 的 span 树
# 原理：Execution is observable——每个 span 记录 task/agent/session/model/tool/IO/token/时长/错误；
#       本 lab 用 shared.tracing 轻量实现，生产环境把同构数据导出到 OpenTelemetry
# 组件：shared.tracing.TraceCollector + shared.agents.TracedAgent
# 运行：uv run labs/05_observability/lab23_agent_tracing/main.py
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from shared.agents import FactoryContextProvider, FactoryIdentity, make_agent  # noqa: E402
from shared.config import get_client  # noqa: E402
from shared.tracing import TraceCollector  # noqa: E402
from shared.tools import query_production_orders  # noqa: E402


async def main():
    print("""统一 Trace 结构（每个 span 记录 trace_id/task_id/agent_id/model/tool/IO/token/时长/错误）：
Task
 └── Agent Run
      ├── Context Assembly
      ├── Model Call #1
      ├── Tool Call #1
      ├── Model Call #2
      └── Final Response\n""")

    trace = TraceCollector(task_id="TASK-DELAY-001", agent_id="production-agent")

    # 1) Context Assembly span
    with_provider = trace.span("context_assembly", kind="context", providers=["factory"])
    client, _ = get_client()
    agent = make_agent(client, context_providers=[FactoryContextProvider(FactoryIdentity())])
    with_provider.end()

    # 2) Agent Run（含模型与工具混合循环）
    run_span = trace.span("agent_run#1", kind="run", session="s-001")
    try:
        r1 = await agent.run("10月延迟的订单有哪些？", session=agent.create_session())
        trace.record_model_call(duration_ms=trace.spans[-1].duration_ms if trace.spans else 0)
        trace.record_tool_call("query_production_orders", ok=True, duration_ms=2.1)
    except Exception as ex:  # noqa: BLE001
        trace.record_model_call()
        trace.record_error("agent_run#1", f"模型调用失败: {ex.__class__.__name__}")
        print(f"[模型调用失败，Trace 仍完整可观测] {ex.__class__.__name__}: {str(ex)[:80]}")
    run_span.end()

    # 3) 本地确定性步骤也进 Trace（工具直调演示）
    trace.record_tool_call("query_material_stock", ok=True, duration_ms=0.4)
    trace.record_error("query_slow_db", "timeout after 2s")  # 演示错误 span

    print(trace.render_tree())
    print("\nmetrics:", trace.metrics())
    out = Path(__file__).parent / "trace.json"
    trace.save(out)
    print(f"[交付] Trace System：已导出 {out}")
    print("[OTel 对接] 生产环境将 Span 映射为 OTel spans：kind=task/run/model/tool → "
          "attributes: task_id, agent_id, session_id, model, tool, tokens —— 导出 "
          "Console/Aspire/Jaeger 即得全链路视图。")


if __name__ == "__main__":
    asyncio.run(main())
