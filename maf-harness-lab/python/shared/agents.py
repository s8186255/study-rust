# 公共库：MAF Agent 组装助手（Lab04/10 等）—— Agent + Session + ContextProvider + 追踪 的组合件
import time
from dataclasses import dataclass

from agent_framework import ContextProvider

from shared.memory import MemoryEngine
from shared.tools import (
    tool_adjust_stock, tool_delete_order, tool_modify_plan, tool_query_faults,
    tool_query_orders, tool_query_quality, tool_query_stock,
)


@dataclass
class FactoryIdentity:
    user_id: str = "u-001"
    name: str = "张工"
    department: str = "production"
    task: str = "分析本月生产交付延期情况"


class FactoryContextProvider(ContextProvider):
    """企业上下文 Provider（Lab10）：
    每次模型调用前自动注入 用户/部门/任务状态/企业知识 —— 与 Middleware 的区别：
    Provider 管理上下文内容；Middleware 拦截和控制执行过程。
    """

    def __init__(self, identity: FactoryIdentity, memory: MemoryEngine | None = None):
        super().__init__(source_id="factory")
        self.identity = identity
        self.memory = memory

    async def before_run(self, *, agent, session, context, state):
        q = "".join(getattr(m, "text", "") or "" for m in context.input_messages)[:120]
        dept = self.identity.department
        knowledge = ""
        if self.memory:
            hits = self.memory.search_knowledge(q or dept)
            knowledge = "\n".join(f"- {d['text']}" for d in hits)
        context.extend_instructions("factory",
            f"【执行上下文】当前用户 {self.identity.name}（{dept} 部门，数据权限仅限本部门）；"
            f"当前任务: {self.identity.task}。"
            + (f"\n【企业知识库检索】\n{knowledge}" if knowledge else ""))


FACTORY_TOOLS = [tool_query_orders, tool_query_stock, tool_query_faults, tool_query_quality,
                 tool_modify_plan, tool_adjust_stock, tool_delete_order]


def make_agent(client, name="FactoryAgent", instructions=None, tools=None,
               context_providers=None, require_persistence=False):
    """组装 MAF ChatClientAgent；instructions 默认给工厂场景角色"""
    return client.as_agent(
        name=name,
        instructions=instructions or (
            "你是工厂运营分析 Agent。回答基于工具返回的数据，标注数据来源；"
            "涉及修改生产计划/库存的操作必须先请求审批，不要自行执行。"),
        tools=tools if tools is not None else FACTORY_TOOLS,
        context_providers=context_providers,
        require_per_service_call_history_persistence=require_persistence,
    )


class TracedAgent:
    """带追踪的 Agent 包装（Lab02/23）：记录每次 model call 的耗时与消息轨迹"""

    def __init__(self, agent, trace):
        self.agent = agent
        self.trace = trace

    async def run(self, question: str, session=None, **kwargs) -> str:
        span = self.trace.span("agent.run", kind="run", question=question[:60])
        t0 = time.perf_counter()
        try:
            response = await self.agent.run(question, session=session, **kwargs)
            self.trace.record_model_call(duration_ms=(time.perf_counter() - t0) * 1000)
            span.end()
            return response.text
        except Exception as ex:  # noqa: BLE001
            span.error = str(ex)
            span.end()
            self.trace.record_error("agent.run", str(ex))
            raise
