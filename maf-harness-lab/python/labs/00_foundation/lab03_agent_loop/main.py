# Lab03 Agent Loop
# 目标：亲手实现简化 Agent Loop（Think→Act→Observe），掌握迭代上限/超时/终止条件/异常退出
# 原理：Loop 是 harness 行动回路的核心——模型每轮提出 Action，本地执行并把 Observation 拼回，
#       直到 Final Answer 或触发任一终止条件；MAF 内置 Function Invocation 是隐式版
# MAF 组件：agent.run（对比内置循环）
# 运行：uv run labs/00_foundation/lab03_agent_loop/main.py
import asyncio
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from shared.config import get_client  # noqa: E402
from shared.tracing import TraceCollector  # noqa: E402
from shared.tools import query_equipment_faults, query_material_stock, query_production_orders  # noqa: E402

TOOLS = {"query_production_orders": query_production_orders,
         "query_material_stock": query_material_stock,
         "query_equipment_faults": query_equipment_faults}

SYSTEM = """你是生产分析 Agent。只能用以下循环格式输出：
Thought: <推理>
Action: <工具名，必须是 query_production_orders/query_material_stock/query_equipment_faults 之一>
Action Input: <JSON 参数，如 {"month": "2026-10"}>
当能回答时输出：Final Answer: <答案>"""


async def my_agent_loop(agent, question: str, trace, max_iterations: int = 6,
                        max_seconds: float = 120.0, max_tool_calls: int = 8) -> str:
    """简化 Agent Loop：最大迭代 / 最大耗时 / 工具调用预算 / 异常退出"""
    t0 = time.perf_counter()
    history = f"{SYSTEM}\n\nQuestion: {question}"
    for i in range(1, max_iterations + 1):
        if time.perf_counter() - t0 > max_seconds:
            return f"[终止] 超过最大执行时间 {max_seconds}s"
        if trace.tool_calls >= max_tool_calls:
            return "[终止] 工具调用预算耗尽"

        resp = await agent.run(f"{history}\n（第 {i} 轮，请按格式输出）")
        text = resp.text
        trace.record_model_call()

        if "Final Answer:" in text:
            trace.span("loop_done", iteration=i)
            return text.split("Final Answer:")[-1].strip()

        # 解析 Action 并执行 → Observation
        action, arg_line = "", "{}"
        for line in text.splitlines():
            if line.startswith("Action:"):
                action = line.split(":", 1)[1].strip()
            if line.startswith("Action Input:"):
                arg_line = line.split(":", 1)[1].strip()
        try:
            import json as _json
            args = _json.loads(arg_line) if arg_line.startswith("{") else {}
        except Exception:  # noqa: BLE001
            args = {}
        try:
            obs = str(TOOLS[action](**args))
        except Exception as ex:  # noqa: BLE001  异常退出保护：错误回传给模型自我纠错
            obs = f"[工具执行错误] {ex}，请修正 Action 后重试"
        trace.record_tool_call(action, not obs.startswith("[工具执行错误"))
        history += f"\nObservation: {obs}"
        print(f"  第{i}轮: Action={action} → {obs[:60]}")
    return "[终止] 达到最大迭代次数"


async def main():
    print("自研 Agent Loop vs MAF 内置 Function Invocation：")
    print("  内置循环：模型在框架内自动完成 Think→Act→Observe（不可观察、不可干预）")
    print("  自研循环：每一步显式可控，可注入限流/预算/终止策略\n")

    client, _ = get_client()
    trace = TraceCollector(task_id="lab03-loop")
    agent = client.as_agent(name="loop", instructions=SYSTEM, tools=[])

    try:
        answer = await my_agent_loop(agent, "10月生产订单的延期情况如何？轴承6205库存够吗？", trace)
    except Exception as ex:
        print(f"[模型调用失败] {ex.__class__.__name__}（端点不可用，循环控制逻辑已在上文演示）")
        return
    print(f"\n[Final Answer] {answer[:200]}")
    print(trace.render_tree())


if __name__ == "__main__":
    asyncio.run(main())
