# Lab11 Memory Architecture
# 目标：区分五类记忆（Session/Task/Long-term/Semantic/Relational）并让 Agent 使用历史经验
# 原理：Memory ≠ Conversation History。会话记忆在 AgentSession；任务进度/长期偏好进库；
#       企业知识进向量库；设备-产品-工艺关系进图库（本 lab 全部用内存实现）
# 组件：shared.memory.MemoryEngine
# 运行：uv run labs/02_context_memory/lab11_memory_architecture/main.py
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from shared.agents import FactoryContextProvider, FactoryIdentity  # noqa: E402
from shared.config import get_client  # noqa: E402
from shared.memory import MemoryEngine  # noqa: E402


def build_memory() -> MemoryEngine:
    m = MemoryEngine()
    # Long-term：用户偏好
    m.remember_user("u-001", "report_style", "只要结论+三行证据，不要长篇")
    m.remember_user("u-001", "focus_equipment", "EQ-07")
    # Semantic：企业知识（生产异常调查过程沉淀）
    m.add_knowledge("2026-09 案例：EQ-07 主轴过热 → 根因是冷却液不足，处理：更换冷却泵并加巡检点")
    m.add_knowledge("2026-10 调查：EQ-07 再次过热，初步判断冷却系统，建议先查冷却液位与泵压")
    m.add_knowledge("轴承6205 供应商批次 B2026-09 游隙超差，与减速机A 批退相关")
    # Relational：设备-产品-工艺关系
    m.add_relation("EQ-07", "减速机A", "车削工序", "冷却系统")
    m.add_relation("减速机A", "PO-2026-1001", "轴承6205", "EQ-07")
    return m


def show_memory(m: MemoryEngine):
    print("[五类记忆现状]")
    print(f"  Session Memory : {list(m.session_memory)}（由 AgentSession 承担）")
    print(f"  Task Memory    : {m.task_memory}")
    print(f"  Long-term      : {m.recall_user('u-001')}")
    hits = m.search_knowledge("EQ-07 过热")
    print(f"  Semantic       : 检索 'EQ-07 过热' → {[d['text'][:38] for d in hits]}")
    print(f"  Relational     : EQ-07 邻接 = {m.neighbors('EQ-07')}")


async def main():
    m = build_memory()

    # 1. 沉淀本次调查过程（Task Memory + Semantic）
    m.set_task_state("TASK-INVEST-EQ07", {"step": "已完成初查", "finding": "冷却液位低", "next": "更换冷却泵"})
    m.append_session("s-001", "user", "EQ-07 又过热了")
    show_memory(m)

    # 2. Agent 在下次分析同一设备时使用历史经验（经 ContextProvider 注入）
    client, _ = get_client()
    provider = FactoryContextProvider(FactoryIdentity(task="分析 EQ-07 设备故障"), m)
    agent = client.as_agent(name="memory-agent", instructions="结合注入的历史经验回答，指出可复用的处理方案。",
                            context_providers=[provider])
    try:
        r = await agent.run("EQ-07 这次又主轴过热报警，怎么处理？")
        print(f"\n[Agent 使用历史经验]\n{r.text[:220]}")
    except Exception as ex:
        print(f"\n[模型调用失败] {ex.__class__.__name__}（端点不可用；五类记忆的读写与检索已在上方演示）")

    print("""
[架构对照]（课程后期替换）
  Session Memory → MAF AgentSession
  Task Memory    → PostgreSQL (agent_task 表)
  Long-term      → PostgreSQL (user_profile 表)
  Semantic       → Qdrant（向量检索替代关键词）
  Relational     → Neo4j（图查询替代邻接表）""")


if __name__ == "__main__":
    asyncio.run(main())
