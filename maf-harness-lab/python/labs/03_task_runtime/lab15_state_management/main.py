# Lab15 State Management
# 目标：区分 AgentSession / AgentState / TaskState / ExecutionState / ToolExecutionState 并显式持久化
# 原理：Conversation History ≠ Task State。模型上下文可被压缩，但 Task State 必须完整保存
#       目标、已完成步骤、待执行步骤与业务约束（State is explicit）
# 组件：shared.memory（State Store）+ shared.task_runtime + MAF AgentSession
# 运行：uv run labs/03_task_runtime/lab15_state_management/main.py
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from shared.config import get_client  # noqa: E402
from shared.memory import MemoryEngine  # noqa: E402
from shared.task_runtime import TaskManager  # noqa: E402
from shared.tools import query_production_orders  # noqa: E402

STATE_DIR = Path(__file__).parent / "state"


async def main():
    STATE_DIR.mkdir(exist_ok=True)
    # ---- 1. AgentSession：对话历史（可序列化，可被压缩）----
    client, _ = get_client()
    agent = client.as_agent(name="state-demo", instructions="简短回答。")
    session = agent.create_session()
    try:
        await agent.run("我叫张工，负责生产部", session=session)
        session_dict = session.to_dict()
        print("[AgentSession]（对话历史，允许压缩）")
        print(f"  session_id={session_dict.get('session_id') if isinstance(session_dict, dict) else '…'} "
              f"已序列化 {len(str(session_dict))} 字符 → 可落盘\n")
    except Exception as ex:
        print(f"[模型调用失败] {ex.__class__.__name__}（端点不可用；Session/Task/ToolExecution 三层状态仍完整演示）\n")

    # ---- 2. TaskState：任务状态（完整、显式、不随上下文压缩丢失）----
    tm = TaskManager(checkpoint_dir=STATE_DIR / "checkpoints")
    task = tm.create("分析订单延期", steps=["查询生产订单", "识别延期单", "综合分析"],
                     constraints=["结论引用数据"])
    tm.enqueue(task)
    tm.start_run(task)
    tm.step_done(task, "查询生产订单", query_production_orders("2026-10"))
    tm.step_done(task, "识别延期单", ["PO-2026-1001", "PO-2026-1003"])
    tm.save_checkpoint(task)
    print("[TaskState]（显式持久化）")
    print(tm.render(task))
    print(f"  已存档: {STATE_DIR / 'checkpoints' / (task.task_id + '.json')}\n")

    # ---- 3. ExecutionState / ToolExecutionState：执行记录（幂等与恢复依据）----
    mem = MemoryEngine(persist_path=STATE_DIR / "state_store.json")
    mem.set_task_state(task.task_id, {"tool_executions": [
        {"id": "te-1", "tool": "query_production_orders", "status": "success", "idempotency_key": "k1"},
        {"id": "te-2", "tool": "identify_delayed", "status": "success", "idempotency_key": "k2"},
    ]})
    mem.save()
    print("[ExecutionState / ToolExecutionState]")
    print(f"  {mem.get_task_state(task.task_id)['tool_executions']}")

    print("""
[关系澄清]
  AgentSession（可压缩的历史） ⊃≠ TaskState（完整任务事实）
  压缩上下文后，Task State 仍完整 —— 恢复靠 TaskState + ToolExecutionState，不靠 Prompt。
  对应 PostgreSQL 设计：AgentSession / AgentTask / AgentRun / AgentCheckpoint / AgentEvent / ToolExecution""")


if __name__ == "__main__":
    asyncio.run(main())
