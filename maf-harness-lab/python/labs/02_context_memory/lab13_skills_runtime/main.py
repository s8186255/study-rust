# Lab13 Skills Runtime
# 目标：实现 Skill 注册/发现/加载/工具绑定/权限控制，区分 Skill 与 Tool
# 原理：Tool 是一个可调用的操作接口；Skill 是一套指导 Agent 完成特定任务的能力定义，
#       可组合多个 Tool，有版本、范围与执行策略
# 组件：shared.skills.SkillRegistry / shared.registry.ToolRegistry
# 运行：uv run labs/02_context_memory/lab13_skills_runtime/main.py
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from shared.config import get_client  # noqa: E402
from shared.registry import ToolRegistry, ToolSpec  # noqa: E402
from shared.skills import Skill, SkillRegistry  # noqa: E402
from shared.tools import FACT_TOOLS  # noqa: E402


def build() -> tuple[ToolRegistry, SkillRegistry]:
    reg = ToolRegistry()
    for name, (fn, risk) in FACT_TOOLS.items():
        reg.register(ToolSpec(name=name, fn=fn, category="function", risk=risk))
    sreg = SkillRegistry(reg)
    sreg.register(Skill(
        name="production_analysis", version="1.2.0",
        description="生产交付延期分析",
        instructions=("按步骤：1)查本月订单→2)标记延期单→3)查对应物料库存→4)查设备故障→5)查质量异常→"
                      "6)交叉定位根因（设备/物料/质量）→7)输出结论+改进建议。结论必须引用工具数据。"),
        tools=["query_production_orders", "query_material_stock", "query_equipment_faults", "query_quality_records"],
        departments=["production"],
    ))
    sreg.register(Skill(
        name="material_planning", version="1.0.0",
        description="物料缺口与补货计划",
        instructions="对比安全库存与需求，输出缺口表与补货建议；调整库存属高风险操作必须审批。",
        tools=["query_material_stock", "adjust_material_stock"],
        departments=["material"],
        policy="approval_required",
    ))
    sreg.register(Skill(
        name="quality_diagnosis", version="2.0.1",
        description="质量异常诊断",
        instructions="从批退记录出发定位批次与工序，输出 4M1E 分析。",
        tools=["query_quality_records", "query_equipment_faults"],
        departments=["*"],
    ))
    return reg, sreg


async def main():
    reg, sreg = build()
    print("[Skill Registry]")
    for s in sreg.skills.values():
        print(f"  {s.name} v{s.version} scope={s.departments} policy={s.policy} tools={s.tools}")

    print("\n[Skill Discovery] 搜索 '分析' →", [s.name for s in sreg.discover("分析")])

    print("\n[Scope 加载] 生产部用户可用技能:",
          [s.name for s in sreg.load_for("production")],
          "（material_planning 对生产部不可见）")

    skill = sreg.skills["production_analysis"]
    print(f"\n[Tool Binding] {skill.name} 声明的工具解析结果:")
    for name, ok in sreg.resolve_tools(skill):
        print(f"  {name:<28s} {'✔ 已绑定' if ok else '✘ 缺失（依赖不满足，禁止加载）'}")

    # Skill 注入 Agent 执行（Skill Instructions 进 system，Skill Tools 进 tools）
    client, _ = get_client()
    agent = client.as_agent(name="skilled-agent",
                            instructions="你是工厂运营 Agent。\n" + sreg.system_prompt_for(skill),
                            tools=[reg.get(t).fn for t in skill.tools])
    try:
        r = await agent.run("分析 2026-10 减速机A 的交付延期原因")
        print(f"\n[Skill 驱动的执行]\n{r.text[:240]}")
    except Exception as ex:
        print(f"\n[模型调用失败] {ex.__class__.__name__}（端点不可用；Skill 注册/发现/绑定已完整演示）")

    print(f"""
[Skill vs Tool]
  Tool  = query_material_stock（一个操作接口）
  Skill = production_analysis（方法论 7 步 + 4 个工具绑定 + 部门范围 + 版本）
  同一个 Tool 可被多个 Skill 组合；Skill 版本化后可灰度升级。""")  # noqa: E501


if __name__ == "__main__":
    asyncio.run(main())
