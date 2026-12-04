# Lab29 Distributed Harness Runtime（Orleans 的 Python asyncio 替身）
# 目标：把任务执行从单进程扩展到"类分布式"运行：Grain 化实体、并发任务、迁移恢复、重复消息、一致性
# 原理：TaskGrain/AgentGrain/SessionGrain/ToolExecutionGrain 按业务实体设计（不要把每次
#       模型调用机械地变成一个 Grain）；按 id 激活 + 状态持久化 + 幂等去重 = Orleans 语义复现
# 运行：uv run labs/06_industrial_harness/lab29_distributed_runtime/main.py
import asyncio
import sys
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from shared.pipeline import ToolPipeline  # noqa: E402
from shared.registry import ToolRegistry, ToolSpec  # noqa: E402
from shared.task_runtime import TaskManager, TaskStatus  # noqa: E402
from shared.tools import FACT_TOOLS  # noqa: E402


class GrainBase:
    """Grain：按 id 激活的有状态实体。Silo=本进程的 GrainCatalog。"""

    def __init__(self, grain_id: str):
        self.grain_id = grain_id


class TaskGrain(GrainBase):
    """任务 Grain：State + Current Step + Checkpoint + Recovery"""

    def __init__(self, grain_id: str, catalog: "GrainCatalog"):
        super().__init__(grain_id)
        self.catalog = catalog
        self.tm = TaskManager(checkpoint_dir=catalog.state_dir / "tasks")
        self.task = self.tm.load_checkpoint(grain_id) or self.tm.create("分布式任务", ["查询生产订单", "查询物料库存"])
        self.tm.enqueue(self.task)

    async def process(self, message: dict):
        """消息驱动：重复消息被幂等去重"""
        if message.get("dedup_key") in self.catalog.seen_messages:
            return f"[去重] message {message['dedup_key']} 已处理"
        self.catalog.seen_messages.add(message.get("dedup_key", str(uuid.uuid4())[:6]))
        self.tm.start_run(self.task)
        pending = self.tm.pending_steps(self.task)
        out = []
        for s in pending:
            tool, args = {"查询生产订单": ("query_production_orders", {"month": "2026-10"}),
                          "查询物料库存": ("query_material_stock", {})}[s["name"]]
            r = await self.catalog.activate("tool", f"tool-{s['name']}").execute(tool, args)
            self.tm.step_done(self.task, s["name"], r.normalized()["data"])
            out.append(s["name"])
        if not self.tm.pending_steps(self.task):
            self.tm.complete(self.task)
        return f"处理步骤 {out}，状态 {self.task.status.value}"


class ToolExecutionGrain(GrainBase):
    """工具执行 Grain：Execution ID + Status + Result + Idempotency"""

    def __init__(self, grain_id: str, catalog: "GrainCatalog"):
        super().__init__(grain_id)
        self.pipe = catalog.pipe

    async def execute(self, tool: str, args: dict):
        r = await self.pipe.invoke(tool, args, idempotent=True)
        return r


class GrainCatalog:
    """Silo：Grain 注册表与激活器（Grain 按 id 唯一，重复激活返回同一实例）"""

    def __init__(self, state_dir: Path):
        self.state_dir = state_dir
        self.state_dir.mkdir(parents=True, exist_ok=True)
        self.grains: dict[tuple[str, str], GrainBase] = {}
        self.seen_messages: set[str] = set()
        reg = ToolRegistry()
        for name, (fn, risk) in FACT_TOOLS.items():
            reg.register(ToolSpec(name=name, fn=fn, category="function"))
        self.pipe = ToolPipeline(reg)

    def activate(self, kind: str, grain_id: str) -> GrainBase:
        key = (kind, grain_id)
        if key not in self.grains:
            cls = {"task": TaskGrain, "tool": ToolExecutionGrain}[kind]
            self.grains[key] = cls(grain_id, self) if kind == "task" else cls(grain_id, self)
        return self.grains[key]


async def main():
    silo1 = GrainCatalog(Path(__file__).parent / "silo1")

    # [1] 多任务并发（两个 TaskGrain 并行处理）
    g1 = silo1.activate("task", "TASK-A")
    g2 = silo1.activate("task", "TASK-B")
    r1, r2 = await asyncio.gather(g1.process({"dedup_key": "m1"}), g2.process({"dedup_key": "m2"}))
    print(f"[并发] Silo-1 双任务并行:\n  TASK-A → {r1}\n  TASK-B → {r2}")

    # [2] 任务迁移：Silo-2 接管（从磁盘存档恢复，Grain 重新激活）
    print("\n[迁移] Silo-2 接管 TASK-A ……")
    silo2 = GrainCatalog(Path(__file__).parent / "silo1")  # 共享状态目录模拟同一存储
    g1_moved = silo2.activate("task", "TASK-A")
    r = await g1_moved.process({"dedup_key": "m3"})
    print(f"  Silo-2 处理 → {r}（已完成步骤未重复执行）")

    # [3] 重复消息去重
    r_dup = await g1_moved.process({"dedup_key": "m3"})
    print(f"[重复消息] 同一消息重放 → {r_dup}")

    # [4] 多用户隔离：两个用户的 TaskGrain 互不可见
    print(f"\n[隔离] TASK-A 状态 {g1.task.status.value}，TASK-B 状态 {g2.task.status.value}，各自存档于 silo1/tasks/")

    print("""
[Orleans 对照]
  GrainCatalog.activate ≈ Silo 的 Grain 激活（按 id 唯一）
  TaskGrain 状态落盘 ≈ Durable State
  seen_messages ≈ 重复消息幂等
  Python 侧用 asyncio 替身理解语义；生产环境按 Lab27 架构用 Orleans(.NET) 承担分布式。""")


if __name__ == "__main__":
    asyncio.run(main())
