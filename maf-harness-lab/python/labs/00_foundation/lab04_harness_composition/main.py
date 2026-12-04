# Lab04 Harness Composition
# 目标：用 MAF 现有组件组装一个基础 Harness：Agent + Session + ContextProvider + Policy + Trace
# 原理：Harness Composition = 把六类组件接到一个执行体上（ChatClient Pipeline / Agent /
#       AgentSession / Middleware / ContextProvider / Function Invocation）
# MAF 组件：client.as_agent(tools, context_providers) / AgentSession / ContextProvider
# 运行：uv run labs/00_foundation/lab04_harness_composition/main.py
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from shared.agents import (FACTORY_TOOLS, FactoryContextProvider, FactoryIdentity,  # noqa: E402
                           TracedAgent, make_agent)
from shared.config import get_client  # noqa: E402
from shared.memory import MemoryEngine  # noqa: E402
from shared.policy import Decision, PolicyEngine, User  # noqa: E402
from shared.tracing import TraceCollector  # noqa: E402

COMPOSITION = """基础 Harness 组成（每个组件一跳）：
  ChatClient ── Agent(instructions) ── AgentSession（记忆）
        ↑ ContextProvider（注入用户/部门/知识）
        │ PolicyEngine（执行边界鉴权）── ApprovalQueue（高风险审批）
        └ TraceCollector（全程可观测）"""


async def main():
    print(COMPOSITION)

    client, _ = get_client()
    memory = MemoryEngine()
    memory.add_knowledge("EQ-07 数控车床 2026-10-09 主轴过热停机 14 小时，导致减速机A 订单 PO-2026-1001 延期")
    memory.add_knowledge("轴承6205 是减速机A 的关键物料，安全库存 50，低于 20 视为紧张")

    identity = FactoryIdentity()
    provider = FactoryContextProvider(identity, memory)
    agent = make_agent(client, context_providers=[provider])
    session = agent.create_session()
    trace = TraceCollector(task_id="lab04-harness")
    h = TracedAgent(agent, trace)

    # 1. 带上下文的第一轮（Provider 自动注入身份与知识）
    print("\n[Run 1] 引用知识库回答")
    try:
        r1 = await h.run("减速机A 本月延期的主要原因是什么？", session=session)
        print(f"[答] {r1[:220]}")

        # 2. Session 记忆验证
        print("\n[Run 2] 同 Session 追问（验证记忆）")
        r2 = await h.run("我刚才问的是什么设备？", session=session)
        print(f"[答] {r2[:150]}")
    except Exception as ex:
        print(f"[模型调用失败] {ex.__class__.__name__}（端点不可用；组合结构与策略层仍继续演示）")

    # 3. 策略边界演示：高风险操作在执行边界被拦截
    policy = PolicyEngine()
    user = User("u-001", identity.name, identity.department, ["operator"])
    d, why = policy.check(user, "adjust_material_stock")
    print(f"\n[Policy] operator 请求 adjust_material_stock → {d.value}（{why}）")
    if d is Decision.NEED_APPROVAL:
        print("[Policy] 审批提示已注入 Agent 行为约束（instructions 中要求先请求审批）")

    print("\n[Trace]")
    print(trace.render_tree())


if __name__ == "__main__":
    asyncio.run(main())
