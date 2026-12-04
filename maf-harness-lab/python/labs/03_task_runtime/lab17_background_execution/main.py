# Lab17 Background Execution
# 目标：后台任务执行——用户离线后继续跑、进度查询、异步通知、取消/暂停
# 原理：长任务与对话解耦：提交任务得到 task_id，后台 Runner 推进并在关键节点回调通知；
#       用户随时通过 CLI 查询进度（对应豆包工作云电脑续跑 / WorkBuddy 任务失败提醒的产品形态）
# 组件：asyncio.create_task + shared.task_runtime
# 运行：uv run labs/03_task_runtime/lab17_background_execution/main.py
import asyncio
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from shared.task_runtime import TaskManager, TaskStatus  # noqa: E402

NOTIFICATIONS: list[str] = []


async def background_runner(tm: TaskManager, task_id: str, notify):
    """后台 Runner：逐步骤推进任务，关键节点发通知"""
    task = tm.tasks[task_id]
    tm.start_run(task, "后台执行")
    for step in tm.pending_steps(task):
        if task.status in (TaskStatus.PAUSED, TaskStatus.FAILED):
            return
        await asyncio.sleep(0.4)  # 模拟长耗时分析
        tm.step_done(task, step["name"], f"后台于 {time.strftime('%H:%M:%S')} 完成")
        notify(f"步骤完成: {step['name']}")
    tm.complete(task)
    notify(f"任务 {task.task_id} 已完成 ✓")


async def main():
    tm = TaskManager()
    task = tm.create("分析近三个月质量问题", steps=["提取质量记录", "按产品聚合", "定位 Top 缺陷", "生成报告"])
    tm.enqueue(task)
    print(f"[提交] 用户离线，任务 {task.task_id} 进入后台")

    bg = asyncio.create_task(background_runner(tm, task.task_id, lambda msg: NOTIFICATIONS.append(msg)))

    # 用户离线……期间随时可查询进度
    for i in range(2):
        await asyncio.sleep(0.5)
        done = [s["name"] for s in task.steps if s["status"] == "done"]
        print(f"[查询进度] {task.task_id} [{task.status.value}] 已完成: {done}")

    await bg
    print(f"[离线通知]（用户回线上时收到）{NOTIFICATIONS}")

    # 取消/暂停演示：新任务跑到一半暂停
    task2 = tm.create("长周期设备预测", steps=["采集数据", "建模", "预测", "输出"])
    tm.enqueue(task2)
    tm.start_run(task2)
    await asyncio.sleep(0.1)
    tm.transition(task2, TaskStatus.PAUSED)
    print(f"[暂停/取消] {task2.task_id} → {task2.status.value}（Runner 检测到暂停即退出）")
    print("\n[要点] 后台任务的进度与状态都在 TaskState 里，与对话连接无关；")
    print("       这就是'云电脑续跑/手机远程派发'的 harness 基础。")


if __name__ == "__main__":
    asyncio.run(main())
