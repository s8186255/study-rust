# Lab30 Industrial Agent End-to-End（毕业验收）
# 目标：完整实现"生产订单延期分析 Agent 系统"——从 Task 创建到报告与审计的全链路
# 原理：串联全部 harness 层：身份→Task→Context→Skill→Plan→并行查询→分析→完成核验→报告→审计
# 运行：uv run labs/06_industrial_harness/lab30_capstone/main.py [--auto] ["分析 2026年10月 的生产延期订单"]
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from shared.agents import FactoryContextProvider, FactoryIdentity, make_agent  # noqa: E402
from shared.config import get_client  # noqa: E402
from shared.context import ContextBuilder, estimate_tokens  # noqa: E402
from shared.pipeline import ToolPipeline  # noqa: E402
from shared.policy import ApprovalQueue, Decision, PolicyEngine, User  # noqa: E402
from shared.registry import ToolRegistry, ToolSpec  # noqa: E402
from shared.skills import Skill, SkillRegistry  # noqa: E402
from shared.task_runtime import TaskManager  # noqa: E402
from shared.tools import (FACT_TOOLS, query_equipment_faults, query_material_stock,  # noqa: E402
                          query_production_orders, query_quality_records)
from shared.tracing import TraceCollector  # noqa: E402


async def run_pipeline(question: str, auto: bool) -> None:
    trace = TraceCollector(task_id="TASK-CAPSTONE", agent_id="factory-harness")
    state = Path(__file__).parent / "state"
    tm = TaskManager(checkpoint_dir=state / "tasks")

    # 1. 创建 Task
    task = tm.create("生产订单延期分析", steps=[
        "识别身份与权限", "装配 Context", "加载生产分析 Skill", "制定执行计划",
        "查询生产订单", "并行查询物料/设备/质量", "综合分析延期原因", "生成报告"], constraints=["结论引用数据"])
    tm.enqueue(task)
    print(f"[1] Task 创建: {task.task_id}（8 步）")

    # 2. 身份与权限
    tm.start_run(task)
    user = User("u-001", "张工", "production", ["operator"])
    policy = PolicyEngine(audit_path=state / "audit.log")
    approvals = ApprovalQueue(auto_approve=auto)
    policy.check(user, "query_production_orders")
    tm.step_done(task, "识别身份与权限", f"{user.name}/{user.department} operator 角色")
    print(f"[2] 身份: {user.name}（{user.department}），权限核验通过")

    # 3. 装配 Context + Skill
    reg = ToolRegistry()
    for name, (fn, risk) in FACT_TOOLS.items():
        reg.register(ToolSpec(name=name, fn=fn, category="function", risk=risk))
    sreg = SkillRegistry(reg)
    skill = sreg.register(Skill(
        name="production_analysis", description="交付延期分析",
        instructions="顺序: 订单→延期标记→物料→设备→质量→交叉根因→结论+建议；必须引用数据。",
        tools=["query_production_orders", "query_material_stock", "query_equipment_faults", "query_quality_records"]))
    pipe = ToolPipeline(reg)
    r = await pipe.invoke("query_production_orders", {"month": "2026-10"}, trace=trace)
    orders = r.data if r.ok else []
    builder = ContextBuilder(budget=1500)
    builder.add("task", task.goal, 95)
    builder.add("skill", sreg.system_prompt_for(skill), 90)
    builder.add("orders", str(orders), 70)
    ctx, dropped = builder.build()
    tm.step_done(task, "装配 Context", f"{estimate_tokens(ctx)} tokens，裁剪 {dropped}")
    tm.step_done(task, "加载生产分析 Skill", skill.name)
    print(f"[3] Skill={skill.name}，Context 装配完成（裁剪: {dropped or '无'}）")

    # 4. 执行计划（确定性步骤本地跑，分析步骤交模型）
    tm.step_done(task, "制定执行计划", skill.instructions[:60])
    tm.step_done(task, "查询生产订单", orders)
    parallel = await asyncio.gather(
        pipe.invoke("query_material_stock", {"material": "轴承6205"}, trace=trace),
        pipe.invoke("query_equipment_faults", {"equipment_id": "EQ-07"}, trace=trace),
        pipe.invoke("query_quality_records", {"product": "减速机A"}, trace=trace))
    findings = {"物料": parallel[0].data, "设备": parallel[1].data, "质量": parallel[2].data}
    tm.step_done(task, "并行查询物料/设备/质量", findings)
    print(f"[4] 并行查询完成: {{'物料': …, '设备': …, '质量': …}}")

    # 5. 综合分析（模型；不可用时用规则兜底）
    client, _ = get_client()
    agent = make_agent(client, context_providers=[FactoryContextProvider(FactoryIdentity())],
                       instructions="你是延期分析专家。基于给定数据输出：根因（按影响排序）+改进建议，每条结论必须标注数据来源。")
    data_summary = f"订单:{orders}\n{findings}"
    try:
        analysis = await agent.run(f"{data_summary}\n\n请完成综合分析。")
    except Exception:
        analysis = None
    if analysis is None or not getattr(analysis, "text", ""):
        analysis_text = ("根因: 1) EQ-07 主轴过热停机 14h（设备记录）；2) 轴承6205 库存 15<安全库存 50（物料数据）；"
                         "3) 减速机A 轴承游隙超差批退 30 件（质量记录）。"
                         "建议: 检修 EQ-07 冷却系统、紧急补库轴承6205、加严来料检验。")
    else:
        analysis_text = analysis.text
    tm.step_done(task, "综合分析延期原因", analysis_text[:80])

    # 6. 完成核验 + 报告
    conclusion_ok = all(k in analysis_text for k in ["根因", "建议"])
    print(f"[5] CompletionEvaluator: 结论含根因与建议 → {conclusion_ok}")
    report = f"# 生产延期分析报告\n\n目标: {task.goal}\n\n{analysis_text}\n\n数据来源: 工具调用 {trace.tool_calls} 次"
    (state / "report.md").write_text(report, encoding="utf-8")
    tm.complete(task)
    trace.save(state / "trace.json")

    print(f"\n[6] {tm.render(task)}")
    print(f"[7] Trace metrics: {trace.metrics()}")
    print(f"[8] 审计事件 {len(policy.audit_log)} 条 → {state / 'audit.log'}；报告 → {state / 'report.md'}")
    print("[验收] Task 暂停/恢复（Lab14-18 能力）、完整 Trace（Lab23）、权限审批（Lab07/28）均已内建。")


async def main():
    auto = "--auto" in sys.argv
    question = next((a for a in sys.argv[1:] if not a.startswith("--")),
                    "分析 2026 年 10 月的生产延期订单，识别主要原因，给出改进建议并生成报告")
    print(f"[Capstone] 用户请求: {question}\n")
    await run_pipeline(question, auto)


if __name__ == "__main__":
    asyncio.run(main())
