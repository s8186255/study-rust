# Lab18 Crash Recovery
# 目标：具备故障恢复能力的任务运行时：Worker 被杀/Silo 重启/结果已产生但状态未写——都能接管
# 原理：Orleans 的 Python 内存替身——Grain=按业务实体组织的有状态对象（按 id 激活、
#       状态持久化、幂等执行）。Grain 围绕有明确状态与生命周期的实体设计，
#       不是把每次模型调用都变成一个 Grain
# 组件：shared.task_runtime + 幂等执行记录
# 运行：uv run labs/03_task_runtime/lab18_crash_recovery/main.py
import asyncio
import sys
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from shared.pipeline import ToolPipeline  # noqa: E402
from shared.registry import ToolRegistry, ToolSpec  # noqa: E402
from shared.task_runtime import TaskManager, TaskStatus  # noqa: E402
from shared.tools import FACT_TOOLS  # noqa: E402


class TaskGrain:
    """TaskGrain：任务实体 —— State + Current Step + Checkpoint + Execution History + Recovery Logic"""

    def __init__(self, task_id: str, tm: TaskManager, pipe: ToolPipeline):
        self.task_id = task_id
        self.tm = tm
        self.pipe = pipe
        self.executions: dict[str, dict] = {}  # tool_execution 记录（write-ahead）

    async def run_step(self, step: str, tool: str, args: dict):
        # Write-ahead：先写执行意图（崩溃后可判"结果可能已产生"）
        exec_id = f"TE-{uuid.uuid4().hex[:6]}"
        self.executions[exec_id] = {"step": step, "tool": tool, "args": args, "status": "RUNNING"}
        task = self.tm.tasks[self.task_id]
        for s in task.steps:
            if s["name"] == step and s["status"] == "done":  # 幂等：不重复
                return f"跳过（已完成）"
        r = await self.pipe.invoke(tool, args, idempotent=True)
        self.executions[exec_id]["status"] = "SUCCESS" if r.ok else r.code
        self.tm.step_done(task, step, r.normalized()["data"])
        self.tm.save_checkpoint(task)
        return r.normalized()


async def main():
    ckpt = Path(__file__).parent / "grain_state"
    tm = TaskManager(checkpoint_dir=ckpt)
    reg = ToolRegistry()
    for name, (fn, risk) in FACT_TOOLS.items():
        reg.register(ToolSpec(name=name, fn=fn, category="function"))
    pipe = ToolPipeline(reg)

    task = tm.create("订单延期分析（可恢复）", steps=["查询生产订单", "查询物料库存", "查询设备状态", "生成报告"])
    tm.enqueue(task)
    tm.start_run(task)

    grain = TaskGrain(task.task_id, tm, pipe)
    await grain.run_step("查询生产订单", "query_production_orders", {"month": "2026-10"})

    print("[故障 1] Worker 被杀死（结果已产生，但状态尚未写入？）")
    # 幂等缓存证明：重启后同一参数调用命中 IDEMPOTENT_HIT，不会产生重复副作用
    r = await pipe.invoke("query_production_orders", {"month": "2026-10"}, idempotent=True)
    print(f"    重启后重放同一工具调用 → code={r.code}（未重复执行）")

    print("\n[故障 2] Silo 重启：Grain 按 task_id 重新激活，从存档恢复状态")
    tm2 = TaskManager(checkpoint_dir=ckpt)
    restored = tm2.load_checkpoint(task.task_id)
    grain2 = TaskGrain(restored.task_id, tm2, pipe)  # Grain 重新激活
    print(f"    Grain 激活 {restored.task_id} [{restored.status.value}]，"
          f"已完成: {[s['name'] for s in restored.steps if s['status'] == 'done']}")
    for step, tool, args in [("查询物料库存", "query_material_stock", {}),
                             ("查询设备状态", "query_equipment_faults", {}),
                             ("生成报告", "query_production_orders", {"month": "2026-10"})]:
        out = await grain2.run_step(step, tool, args)
        print(f"    {step} → {str(out)[:60]}")
    tm2.complete(restored)
    print("\n[最终状态]")
    print(tm2.render(restored))
    print(f"\n[执行历史] {list(grain2.executions.values())}")
    print("""
[Grain 设计原则]（对应 Lab29）
  TaskGrain / AgentGrain / ToolExecutionGrain 围绕业务实体设计；
  故障矩阵：Worker 被杀→重启激活；结果已产生状态未写→幂等键判重；
  MCP 中断→重试+熔断（Lab08）；DB 断连→重试背退。""")


if __name__ == "__main__":
    asyncio.run(main())
