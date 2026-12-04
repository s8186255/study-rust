# Lab14 Task Lifecycle
# 目标：区分 Session/Run/Task 三概念，实现任务状态机（Created→Queued→Running→Completed/Failed…）
# 原理：Session 是交互会话；Run 是一次执行；Task 是有目标、生命周期与结果的业务任务。
#       一个 Session 可创建多个 Task，一个 Task 可经历多个 Run
# 组件：shared.task_runtime.TaskManager
# 运行：uv run labs/03_task_runtime/lab14_task_lifecycle/main.py
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from shared.task_runtime import TaskManager, TaskStatus  # noqa: E402
from shared.tools import (query_equipment_faults, query_material_stock,  # noqa: E402
                          query_production_orders)

SESSION_ID = "session-factory-001"


async def main():
    tm = TaskManager()
    print(f"Session: {SESSION_ID}")
    print("""    ├── Task 001: 分析订单延期
    │       ├── Run 001
    │       └── Completed
    └── Task 002: 分析设备故障
            ├── Run 001
            └── Running\n""")

    # Task 001：分析订单延期
    t1 = tm.create("分析 2026-10 订单延期原因",
                   steps=["查询生产订单", "识别延期单", "查询物料库存", "综合分析"],
                   constraints=["结论必须引用数据", "不外泄销售数据"])
    tm.enqueue(t1)
    tm.start_run(t1, "第一轮执行")
    print(f"状态流转: Created → Queued → Running（Run {t1.runs[0].run_id}）")

    for step, result in [("查询生产订单", query_production_orders("2026-10")),
                         ("识别延期单", [o["order_id"] for o in query_production_orders("2026-10") if o["status"] == "delayed"]),
                         ("查询物料库存", query_material_stock("轴承6205"))]:
        await asyncio.sleep(0.1)
        tm.step_done(t1, step, result)
    # 模拟人工审批暂停
    tm.transition(t1, TaskStatus.WAITING_APPROVAL)
    print(tm.render(t1))
    print("  （暂停：综合分析需要审批后继续）")
    tm.transition(t1, TaskStatus.RUNNING)
    tm.step_done(t1, "综合分析", {"root_causes": ["EQ-07 停机 14h", "轴承6205 库存 15<50"]})
    tm.complete(t1)
    print(tm.render(t1))

    # Task 002：同一 Session 的另一个任务，中途失败
    t2 = tm.create("分析 EQ-12 设备故障", steps=["查询设备故障", "输出报告"])
    tm.enqueue(t2)
    tm.start_run(t2)
    tm.step_done(t2, "查询设备故障", query_equipment_faults("EQ-12"))
    tm.fail(t2, "报告生成工具超时")
    print(tm.render(t2))

    print(f"""
[状态机全景]
Created → Queued → Running → Completed
                     ├── WaitingForApproval / WaitingForInput / Paused（可回 Running）
                     └── Failed
Task 001 经历: {t1.status.value}；Task 002 终态: {t2.status.value}（error={t2.error}）""")


if __name__ == "__main__":
    asyncio.run(main())
