# Lab28 Enterprise Identity & Policy
# 目标：企业级执行权限体系：Tenant/User/Department/AgentIdentity/Skill/Tool 权限/数据范围/审批/审计
# 原理：重点测试——生产部门 Agent 能否读销售敏感数据？能否执行超授权操作？答案必须都是"否"
# 组件：shared.policy（PolicyEngine + ApprovalQueue + 审计日志）
# 运行：uv run labs/06_industrial_harness/lab28_identity_policy/main.py [--auto]
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from shared.pipeline import ToolPipeline  # noqa: E402
from shared.policy import (ApprovalQueue, Decision, PolicyEngine, ROLE_RULES,  # noqa: E402
                           TOOL_RISK, User)
from shared.registry import ToolRegistry, ToolSpec  # noqa: E402
from shared.skills import Skill, SkillRegistry  # noqa: E402
from shared.tools import FACT_TOOLS  # noqa: E402


def main():
    auto = "--auto" in sys.argv
    reg = ToolRegistry()
    for name, (fn, risk) in FACT_TOOLS.items():
        reg.register(ToolSpec(name=name, fn=fn, category="function", risk=risk))
    sreg = SkillRegistry(reg)
    sreg.register(Skill(name="sales_analysis", tools=["query_quality_records"],
                        description="销售分析", departments=["sales"]))
    policy = PolicyEngine(audit_path=Path(__file__).parent / "audit.log")
    approvals = ApprovalQueue(auto_approve=auto)

    prod_user = User("u-001", "张工", "production", ["operator"])
    sales_user = User("u-201", "钱经理", "sales", ["manager"])

    print("[身份体系] Tenant=本厂 | User=张工(prod) / 钱经理(sales) | AgentIdentity=FactoryAgent")
    print(f"[Skill Permission] 生产部可用技能: {[s.name for s in sreg.load_for('production')]}")
    print(f"[Tool Permission] manager 角色规则: {ROLE_RULES['manager']}")
    print(f"[风险矩阵] {dict(TOOL_RISK)}\n")

    tests = [
        (prod_user, "query_quality_records", {"department": "sales"}, "越权读取销售部门敏感数据"),
        (prod_user, "adjust_material_stock", {"material": "轴承6205", "delta": 100}, "超出授权的高风险操作"),
        (sales_user, "query_quality_records", {}, "sales 部门正常查询"),
    ]
    for user, tool, args, scenario in tests:
        print(f"[测试] {scenario}")
        d, why = policy.check(user, tool)
        if d is not Decision.DENY:
            d = policy.check_data_scope(user, tool, args)
            print(f"  数据范围检查 → {d.value}")
        if d is Decision.NEED_APPROVAL:
            req = approvals.request(user, tool, args, why)
            ok = approvals.resolve(req, approve=None if not auto else True)
            print(f"  审批 {req} → {'通过' if ok else '拒绝'}")
            if ok:
                print(f"  ✓ 已执行（审计留痕）")
        print()

    print("[Audit Log]")
    for e in policy.audit_log:
        print(f"  {e}")
    print("\n[验收] 生产用户读销售数据 → DENY；生产用户高风险写操作 → 审批/拒绝；销售用户正常 → ALLOW。")


if __name__ == "__main__":
    main()
