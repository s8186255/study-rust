# Lab19 Planning & Todo
# 目标：任务拆解→计划→执行清单（Todo）→进度跟踪→动态重规划
# 原理：Plan/Execute 模式——先让模型把目标拆成可执行步骤清单，再逐步执行并跟踪进度；
#       MAF Harness 内置 Todo 与 Plan/Execute，本 lab 理解其机制后应优先用内置能力
# MAF 组件：agent.run(options={"response_format": PydanticPlan}) 结构化输出
# 运行：uv run labs/04_orchestration/lab19_planning_todo/main.py
import asyncio
import sys
from pathlib import Path
from pydantic import BaseModel, Field

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from shared.config import get_client  # noqa: E402
from shared.task_runtime import TaskManager  # noqa: E402
from shared.tools import (query_equipment_faults, query_material_stock,  # noqa: E402
                          query_production_orders, query_quality_records)

GOAL = "分析本月生产延期的主要原因"


class Plan(BaseModel):
    goal: str
    steps: list[str] = Field(description="按依赖顺序排列的执行步骤")
    risks: list[str] = Field(default_factory=list)


class CompletionEvaluator:
    """完成判定器：不依赖模型自己宣布完成，用清单核验"""

    def __init__(self, tm, task):
        self.tm = tm
        self.task = task

    def is_complete(self) -> tuple[bool, str]:
        pending = self.tm.pending_steps(self.task)
        return (len(pending) == 0, f"待执行 {len(pending)} 步: {[s['name'] for s in pending]}")


async def generate_plan(agent) -> Plan:
    resp = await agent.run(f"把目标拆解为可执行步骤清单：{GOAL}。可用工具：生产订单/物料库存/设备故障/质量记录查询。",
                           options={"response_format": Plan})
    return resp.value


def dynamic_replan(task, reason: str) -> str:
    """动态重规划：发现新事实时插入步骤"""
    new_step = f"[重规划] {reason}"
    task.steps.append({"name": new_step, "status": "pending", "result": None})
    return new_step


async def main():
    # 离线兜底计划 + 在线生成对比
    fallback = Plan(goal=GOAL, steps=["1. 获取本月生产订单", "2. 识别延期订单", "3. 查询物料库存",
                                      "4. 查询设备故障", "5. 查询质量异常", "6. 综合分析", "7. 生成报告"],
                    risks=["库存数据可能滞后"])
    try:
        client, _ = get_client()
        planner = client.as_agent(name="planner", instructions="你是生产分析规划器。")
        plan = await generate_plan(planner)
        if plan is None:
            raise RuntimeError("模型不可用")
        src = "模型生成"
    except Exception as ex:  # noqa: BLE001
        plan, src = fallback, f"模型不可用（{ex.__class__.__name__}），使用兜底计划"
    print(f"[Plan]（{src}）goal={plan.goal}\n  steps: {plan.steps}\n  risks: {plan.risks}")

    # 计划 → Task 清单（Todo Management）
    tm = TaskManager()
    task = tm.create(plan.goal, steps=plan.steps, constraints=["结论引用数据"])
    tm.enqueue(task)
    tm.start_run(task)

    executors = {"获取本月生产订单": lambda: query_production_orders("2026-10"),
                 "1. 获取本月生产订单": lambda: query_production_orders("2026-10"),
                 "识别延期订单": lambda: [o["order_id"] for o in query_production_orders("2026-10") if o["status"] == "delayed"],
                 "2. 识别延期订单": lambda: [o["order_id"] for o in query_production_orders("2026-10") if o["status"] == "delayed"]}
    for step in tm.pending_steps(task):
        fn = executors.get(step["name"])
        if fn:
            tm.step_done(task, step["name"], fn())
        else:
            tm.step_done(task, step["name"], "（演示：调用对应工具/Agent）")

    # 动态重规划
    new_step = dynamic_replan(task, "发现轴承6205 低于安全库存，插入库存专项检查")
    tm.step_done(task, new_step, {"stock": 15, "safe": 50})
    print(f"\n[Todo 进度]\n{tm.render(task)}")

    evaluator = CompletionEvaluator(tm, task)
    print(f"\n[CompletionEvaluator] 完成: {evaluator.is_complete()}")
    print("[要点] Plan 在 TaskState 里、进度有核验器，模型宣布完成 ≠ 真完成。")


if __name__ == "__main__":
    asyncio.run(main())
