# Lab07 Tool Security
# 目标：实现工具权限控制：RBAC + 风险分级 + 人工审批 + 数据隔离，全部在执行边界实施
# 原理：权限绝不能只写进 Prompt（提示词可被注入绕过）；Authorization Middleware
#       在 Pipeline 前置检查：角色→工具、风险→审批、部门→数据
# MAF 组件：可映射为函数调用中间件（Agent Middleware 在工具执行前拦截）
# 运行：uv run labs/01_tool_runtime/lab07_tool_security/main.py [--auto]
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from shared.pipeline import ToolPipeline  # noqa: E402
from shared.policy import ApprovalQueue, Decision, PolicyEngine, User  # noqa: E402
from shared.registry import ToolRegistry, ToolSpec  # noqa: E402
from shared.tools import FACT_TOOLS  # noqa: E402

RISK_TABLE = """| 操作             | 风险 | 控制方式     |
| 查询生产订单/库存 | 低   | 自动执行     |
| 修改生产计划      | 中   | 权限校验+审批 |
| 修改物料库存      | 高   | 人工审批     |
| 删除生产订单      | 高   | 严格审批     |"""


async def main():
    auto = "--auto" in sys.argv
    print(RISK_TABLE, "\n[原则] 权限校验必须在服务端工具执行边界实施，Prompt 约束只是辅助\n")

    reg = ToolRegistry()
    for name, (fn, risk) in FACT_TOOLS.items():
        reg.register(ToolSpec(name=name, fn=fn, category="function", risk=risk))
    pipe = ToolPipeline(reg)
    policy = PolicyEngine(audit_path=Path(__file__).parent / "audit.log")
    approvals = ApprovalQueue(auto_approve=auto)

    operator = User("u-101", "李操作员", "production", ["operator"])
    planner = User("u-102", "王计划员", "production", ["planner"])

    cases = [
        (operator, "query_production_orders", {"month": "2026-10"}),   # 低风险 自动
        (operator, "modify_production_plan", {"order_id": "PO-2026-1001", "new_plan": "插单"}),  # RBAC 拒绝
        (planner, "modify_production_plan", {"order_id": "PO-2026-1001", "new_plan": "插单优先交齿轮箱B"}),  # 中风险 审批
        (operator, "adjust_material_stock", {"material": "轴承6205", "delta": 100}),  # RBAC 拒绝
    ]
    for user, tool, args in cases:
        d, why = policy.check(user, tool)
        print(f"[{user.name} ({user.roles[0]})] {tool} → {d.value}（{why}）")
        if d is Decision.DENY:
            continue
        if d is Decision.NEED_APPROVAL:
            req_id = approvals.request(user, tool, args, why)
            ok = approvals.resolve(req_id, approve=None if not auto else True)
            print(f"  审批 {req_id}: {'通过' if ok else '拒绝'}")
            if not ok:
                continue
        r = await pipe.invoke(tool, args)
        print(f"  执行 → code={r.code} data={str(r.data)[:70]}")

    # 数据隔离测试
    d = policy.check_data_scope(operator, "query_sales_data", {"department": "sales"})
    print(f"\n[数据隔离] 生产部用户查询销售部数据 → {d.value}")

    print("\n[审计日志]")
    for e in policy.audit_log:
        print(f"  {e}")
    print(f"\n[审批队列] {[p['status'] for p in approvals.pending]}")
    print("（--auto 参数自动批准；无参数时在命令行交互审批）")


if __name__ == "__main__":
    import asyncio
    asyncio.run(main())
