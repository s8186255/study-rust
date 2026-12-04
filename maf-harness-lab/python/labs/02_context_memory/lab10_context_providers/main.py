# Lab10 Context Provider
# 目标：用 MAF ContextProvider 扩展机制实现多类上下文自动注入；理解 Provider vs Middleware
# 原理：Provider 负责"提供和管理上下文"（每次 run 前自动注入）；Middleware 负责
#       "拦截、观察、控制执行过程"（计时/鉴权/重试）——职责不同不可混用
# MAF 组件：ContextProvider(source_id) / before_run / context.extend_instructions
# 运行：uv run labs/02_context_memory/lab10_context_providers/main.py
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from agent_framework import ContextProvider  # noqa: E402
from shared.agents import FactoryIdentity  # noqa: E402
from shared.config import get_client  # noqa: E402
from shared.memory import MemoryEngine  # noqa: E402
from shared.tools import tool_query_orders  # noqa: E402


class UserContextProvider(ContextProvider):
    """用户上下文：身份/部门/偏好"""

    def __init__(self, identity: FactoryIdentity):
        super().__init__(source_id="user")
        self.identity = identity

    async def before_run(self, *, agent, session, context, state):
        context.extend_instructions("user",
            f"【用户】{self.identity.name}（{self.identity.department} 部门）；回答需面向车间现场，直给结论。")


class KnowledgeProvider(ContextProvider):
    """企业知识 Provider：按问题检索知识库"""

    def __init__(self, memory: MemoryEngine):
        super().__init__(source_id="knowledge")
        self.memory = memory

    async def before_run(self, *, agent, session, context, state):
        q = "".join(getattr(m, "text", "") or "" for m in context.input_messages)[:100]
        hits = self.memory.search_knowledge(q or "生产")
        if hits:
            context.extend_instructions("knowledge", "【企业知识】\n" + "\n".join(f"- {d['text']}" for d in hits))


class TaskStateProvider(ContextProvider):
    """业务数据 Provider：任务进度注入"""

    def __init__(self, progress: str):
        super().__init__(source_id="task")
        self.progress = progress

    async def before_run(self, *, agent, session, context, state):
        context.extend_instructions("task", f"【任务进度】{self.progress}")


async def main():
    memory = MemoryEngine()
    memory.add_knowledge("EQ-07 主轴过热停机 14 小时 → PO-2026-1001 延期 6 天")
    memory.add_knowledge("轴承6205 库存 15，低于安全库存 50")
    identity = FactoryIdentity()

    client, _ = get_client()
    agent = client.as_agent(
        name="provider-demo", instructions="综合注入的上下文回答，标注信息来源。",
        tools=[tool_query_orders],
        context_providers=[UserContextProvider(identity), KnowledgeProvider(memory),
                           TaskStateProvider("已完成订单查询，待分析原因")],
    )

    print("[对照实验] 同一问题：无 Provider vs 有 Provider")
    q = "减速机A 为什么延期？"

    try:
        bare = client.as_agent(name="bare", instructions="回答问题。")
        r0 = await bare.run(q)
        print(f"\n[无 Provider]\n{r0.text[:160]}")

        session = agent.create_session()
        r1 = await agent.run(q, session=session)
        print(f"\n[三个 Provider 注入后]\n{r1.text[:200]}")
    except Exception as ex:
        print(f"[模型调用失败] {ex.__class__.__name__}（端点不可用；四类 Provider 的注入机制见上方类定义）")

    print("""
[Provider vs Middleware]
  Provider：决定模型"看到什么"（用户/知识/任务状态自动装配）
  Middleware：控制"执行过程"（拦截、计时、鉴权、重试）
  Lab23 的 Trace 走 Middleware 通道；本 Lab 的四类 Provider 走上下文通道。""")


if __name__ == "__main__":
    asyncio.run(main())
