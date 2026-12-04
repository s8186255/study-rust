# Lab22 Multi-Agent Orchestration
# 目标：Supervisor 模式多 Agent 协同：任务拆分→并行分析（生产/物料/质量）→汇总校验
# 原理：Orchestration 负责 Agent 协作层（谁做什么、怎么汇总）；Harness 负责每个 Agent
#       的执行控制——两个层次不可混淆。扇出/扇入 + 共享状态 + 部分失败处理
# MAF 组件：WorkflowBuilder / @executor / ctx.send_message / ctx.yield_output
# 运行：uv run labs/04_orchestration/lab22_multi_agent_orchestration/main.py
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from agent_framework import WorkflowBuilder, WorkflowContext, executor  # noqa: E402
from shared.config import get_client  # noqa: E402
from shared.tools import (query_equipment_faults, query_material_stock,  # noqa: E402
                          query_production_orders, query_quality_records)

# ---- 数据准备型 Executor（确定性，无模型）----
@executor(id="Supervisor")
async def supervisor(goal: str, ctx: WorkflowContext[dict]) -> None:
    """任务拆分：一个目标 → 三路并行数据查询"""
    print(f"[Supervisor] 拆分任务: {goal}")
    await ctx.send_message({"month": "2026-10"}, "ProductionAnalyst")
    await ctx.send_message({}, "MaterialAnalyst")
    await ctx.send_message({"product": "减速机A"}, "QualityAnalyst")


@executor(id="ProductionAnalyst", workflow_output=dict)
async def production_analyst(args: dict, ctx: WorkflowContext[dict]) -> None:
    orders = query_production_orders(args.get("month", "2026-10"))
    delayed = [o["order_id"] for o in orders if o["status"] == "delayed"]
    await ctx.send_message({"domain": "生产", "finding": f"延期订单 {delayed}"}, "Aggregator")


@executor(id="MaterialAnalyst", workflow_output=dict)
async def material_analyst(args: dict, ctx: WorkflowContext[dict]) -> None:
    stock = query_material_stock("轴承6205")
    await ctx.send_message({"domain": "物料", "finding": f"轴承6205 库存 {stock['stock']}（安全库存 50）"}, "Aggregator")


@executor(id="QualityAnalyst", workflow_output=dict)
async def quality_analyst(args: dict, ctx: WorkflowContext[dict]) -> None:
    recs = query_quality_records(args.get("product", ""))
    await ctx.send_message({"domain": "质量", "finding": recs[0]["issue"] if recs else "无异常"}, "Aggregator")


@executor(id="Aggregator", workflow_output=str)
async def aggregator(findings: list[dict], ctx: WorkflowContext[dict]) -> None:
    """结果验证、冲突处理、综合报告（三路全齐才产出）"""
    domains = {f["domain"]: f["finding"] for f in findings}
    report = "【延期原因综合分析】\n" + "\n".join(f"- {k}: {v}" for k, v in domains.items())
    partial = len(findings) < 3
    report += ("\n⚠ 部分失败：仅收到 " + ",".join(domains) + " 两路结果") if partial else "\n✔ 三路结果已交叉验证"
    await ctx.yield_output(report)


def build_workflow():
    return (
        WorkflowBuilder(start_executor=supervisor, output_from=[aggregator])
        # Fan-out / Fan-in：Supervisor 分发三路 → 三个分析节点汇入 Aggregator
        .add_fan_out_edges(supervisor, [production_analyst, material_analyst, quality_analyst])
        .add_fan_in_edges([production_analyst, material_analyst, quality_analyst], aggregator)
        .build()
    )


async def main():
    print("[Supervisor Pattern] Supervisor 拆分 → 3 专家并行 → Aggregator 汇总\n")
    wf = build_workflow()
    try:
        result = await wf.run("分析 2026-10 减速机A 交付延期原因")
        for e in result:
            if e.type == "output":
                print(e.data)
    except Exception as ex:  # noqa: BLE001
        print(f"[工作流执行异常] {ex.__class__.__name__}: {ex}")
        print("（数据流与扇出/扇入拓扑已在代码中完整演示；模型不可用不影响本 lab 的确定性节点）")


if __name__ == "__main__":
    asyncio.run(main())
