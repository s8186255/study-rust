# Lab02 Agent Execution Lifecycle
# 目标：还原一次 Agent Run 的完整生命周期（Request→Session→BuildRequest→Inference→ToolCall→…→SessionUpdate）
# 原理：生命周期中每一跳都可观察——记录模型调用、工具调用、Token、耗时，才能诊断与优化
# MAF 组件：agent.run / response.messages（FunctionCall/FunctionResult）/ usage_details
# 运行：uv run labs/00_foundation/lab02_execution_lifecycle/main.py
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from shared.agents import make_agent, TracedAgent  # noqa: E402
from shared.config import get_client  # noqa: E402
from shared.tracing import TraceCollector  # noqa: E402
from shared.tools import tool_query_orders, tool_query_stock  # noqa: E402

LIFECYCLE = """User Request
    ↓ AgentSession / ContextProvider 装配上下文
    ↓ Build Model Request → LLM Inference
    ↓ FunctionCall? ──是──→ 工具执行 → FunctionResult → 继续 Inference
    └────否────→ Final Response → Session Update → Run Completed"""


def print_lifecycle_trace(response):
    """从 response.messages 还原调用链"""
    print("\n[消息轨迹（还原调用链）]")
    for m in response.messages:
        role = getattr(m, "role", m)
        contents = []
        for c in getattr(m, "contents", []):
            kind = type(c).__name__
            text = getattr(c, "text", None) or getattr(c, "function_name", "") or ""
            contents.append(f"{kind}:{str(text)[:60]}")
        print(f"  {role} → {' | '.join(contents) if contents else str(getattr(m, 'text', ''))[:60]}")


async def main():
    print(LIFECYCLE)
    client, cfg = get_client()
    trace = TraceCollector(task_id="lab02-lifecycle")
    agent = make_agent(client, tools=[tool_query_orders, tool_query_stock],
                       instructions="需要数据时必须调用工具；回答末尾注明使用了哪些工具。")
    h = TracedAgent(agent, trace)

    question = "10月延迟的订单有哪些？涉及物料库存紧张吗？"
    session = agent.create_session()
    try:
        resp = await agent.run(question, session=session)
    except Exception as ex:  # noqa: BLE001
        print(f"[模型调用失败] {ex.__class__.__name__}: {str(ex)[:100]}")
        print("（端点不可用；生命周期阶段与 Trace 机制仍完整演示）")
        print(trace.render_tree())
        return

    print_lifecycle_trace(resp)
    usage = getattr(resp, "usage_details", None)
    if usage is not None:
        print(f"\n[Token] in={getattr(usage, 'input_token_count', '?')} out={getattr(usage, 'output_token_count', '?')}")
    print(f"\n[Session 已更新] session_id={session.session_id}，messages={len(getattr(session, 'messages', []) or [])}")
    print(trace.render_tree())
    print("metrics:", trace.metrics())
    trace.save(Path(__file__).parent / "lifecycle_trace.json")
    print("[交付] 生命周期 Trace 已保存 lifecycle_trace.json")


if __name__ == "__main__":
    asyncio.run(main())
