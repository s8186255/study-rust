# Lab16 Checkpoint & Resume
# 目标：多步骤任务在第 3 步后强制终止，重启后恢复状态、识别已完成工作、从正确步骤继续
# 原理：恢复 = TaskState 存档 + 工具执行记录（幂等）。MAF 会话恢复 ≠ 外部副作用恢复：
#       已执行的外部工具仍需幂等/执行记录保证不重复执行
# 组件：shared.task_runtime（checkpoint/load_checkpoint）+ ToolExecutionState
# 运行：uv run labs/03_task_runtime/lab16_checkpoint_resume/main.py
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from shared.pipeline import ToolPipeline  # noqa: E402
from shared.registry import ToolRegistry, ToolSpec  # noqa: E402
from shared.task_runtime import TaskManager, TaskStatus  # noqa: E402
from shared.tools import FACT_TOOLS  # noqa: E402

STATE_DIR = Path(__file__).parent / "checkpoints"
STEPS = ["查询生产订单", "查询物料库存", "查询设备状态", "分析延期原因", "生成报告"]


async def execute_step(tm: TaskManager, task_id: str, pipe: ToolPipeline, step: str):
    """执行一步：先查执行记录避免重复执行已成功的外部操作"""
    task = tm.tasks[task_id]
    for s in task.steps:
        if s["name"] == step and s["status"] == "done":
            print(f"    ↳ [幂等] '{step}' 已完成，跳过（历史结果: {str(s['result'])[:40]}）")
            return
    tool = {"查询生产订单": ("query_production_orders", {"month": "2026-10"}),
            "查询物料库存": ("query_material_stock", {}),
            "查询设备状态": ("query_equipment_faults", {}),
            "分析延期原因": ("query_quality_records", {}),
            "生成报告": ("query_production_orders", {"month": "2026-10"})}[step]
    r = await pipe.invoke(tool[0], tool[1], idempotent=(step == "生成报告"))
    tm.step_done(task, step, r.normalized()["data"] if r.ok else r.message)


async def main():
    # ---- 进程 1：执行前 3 步后崩溃 ----
    tm = TaskManager(checkpoint_dir=STATE_DIR)
    reg = ToolRegistry()
    for name, (fn, risk) in FACT_TOOLS.items():
        reg.register(ToolSpec(name=name, fn=fn, category="function"))
    pipe = ToolPipeline(reg)

    task = tm.create("分析 2026-10 交付延期", steps=STEPS)
    tm.enqueue(task)
    tm.start_run(task)
    print("[进程 1] 执行前 3 步……")
    for step in STEPS[:3]:
        await execute_step(tm, task.task_id, pipe, step)
    tm.save_checkpoint(task)
    print(tm.render(task))
    print("\n*** 进程被强制终止（模拟 crash）***\n")
    del tm  # 模拟内存丢失

    # ---- 进程 2：重启恢复 ----
    print("[进程 2] 重启，从存档恢复……")
    tm2 = TaskManager(checkpoint_dir=STATE_DIR)
    task = tm2.load_checkpoint(task.task_id)
    assert task is not None
    tm2.transition(task, TaskStatus.RUNNING)
    tm2.start_run(task, "crash 后恢复")
    pending = tm2.pending_steps(task)
    print(f"  识别已完成: {[s['name'] for s in task.steps if s['status'] == 'done']}")
    print(f"  待执行步骤: {[s['name'] for s in pending]}")
    for step in [s["name"] for s in pending]:
        await execute_step(tm2, task.task_id, pipe, step)
    tm2.complete(task)
    print("\n[恢复后]")
    print(tm2.render(task))
    print("\n[要点] 恢复靠 TaskState 存档 + 工具幂等；外部副作用（写库/删单）必须由执行记录兜底。")


if __name__ == "__main__":
    asyncio.run(main())
