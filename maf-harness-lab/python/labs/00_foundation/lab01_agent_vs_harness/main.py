# Lab01 Agent vs Harness
# 目标：对比 ChatClient 裸调 / MAF Agent+Tool / Harness 三种方式的执行过程与工程差异
# 原理：LLM 无状态只生成文本；Agent=模型+指令+工具的循环封装；
#       Harness=Agent+Session+Context+Policy+Trace 的完整执行系统（模型是引擎，harness 是整车）
# MAF 组件：OpenAIChatCompletionClient / client.as_agent / @ai_function
# 运行：uv run labs/00_foundation/lab01_agent_vs_harness/main.py
import asyncio
import json
import sys
import time
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from shared.agents import make_agent  # noqa: E402
from shared.config import get_client, load_config  # noqa: E402
from shared.tracing import TraceCollector  # noqa: E402
from shared.tools import tool_query_orders  # noqa: E402


# ---- 方式 1：裸调 ChatClient（HTTP 层，展示 LLM 本质）----
async def way1_raw_chat(question: str) -> str:
    cfg = load_config()
    body = json.dumps({
        "model": cfg.model,
        "messages": [{"role": "user", "content": question}],
    }).encode()
    req = urllib.request.Request(
        cfg.base_url.rstrip("/") + "/chat/completions", data=body,
        headers={"Content-Type": "application/json", "Authorization": f"Bearer {cfg.api_key}"})
    with urllib.request.urlopen(req, timeout=60) as resp:
        data = json.loads(resp.read())
    return data["choices"][0]["message"]["content"]


# ---- 方式 2：MAF Agent + Tool ----
async def way2_maf_agent(client, question: str) -> str:
    agent = client.as_agent(name="weather", instructions="你是工厂运营助手，用工具查数据再回答。",
                            tools=[tool_query_orders])
    resp = await agent.run(question)
    return resp.text


# ---- 方式 3：Harness（Agent + Trace + Session + 可观测的执行包装）----
async def way3_harness(client, question: str) -> str:
    trace = TraceCollector(task_id="lab01", agent_id="factory-harness")
    agent = make_agent(client)
    from shared.agents import TracedAgent
    h = TracedAgent(agent, trace)
    answer = await h.run(question, session=agent.create_session())
    print(trace.render_tree())
    print("metrics:", trace.metrics())
    return answer


async def main():
    question = "2026年10月有哪些生产订单？交付状态如何？"

    print("""架构对比（交付成果：架构图）
┌────────────────┐   ┌─────────────────────┐   ┌──────────────────────────────┐
│ ChatClient 裸调 │   │ MAF Agent            │   │ Harness                       │
│ = HTTP + 模型    │   │ = 模型+指令+工具循环   │   │ = Agent+Session+Context+Policy│
│ 无记忆 无行动     │   │ 有行动 无策略/追踪     │   │  +Trace+Task Runtime 完整系统  │
└────────────────┘   └─────────────────────┘   └──────────────────────────────┘
Harness ≠ Agent：Agent 解决"一次怎么答"，Harness 解决"整个任务怎么可靠完成"。
Harness ≠ Workflow：Workflow 是控制面（图编排），Harness 还包含工具执行、上下文、治理。\n""")

    for i, way in enumerate((way1_raw_chat, None, None), start=1):
        print(f"\n===== 方式 {i} =====")
        t0 = time.perf_counter()
        try:
            if i == 1:
                out = await way(question)
            elif i == 2:
                client, _ = get_client()
                out = await way2_maf_agent(client, question)
            else:
                client, _ = get_client()
                out = await way3_harness(client, question)
            print(f"[输出] {out[:180]}")
        except Exception as ex:  # noqa: BLE001
            print(f"[失败] {ex}")
        print(f"[耗时] {(time.perf_counter() - t0) * 1000:.0f}ms")


if __name__ == "__main__":
    asyncio.run(main())
