# 公共库：Tool Security（Lab07/28）—— RBAC、风险分级、审批流、数据隔离、审计日志
# 原则：权限校验在工具执行边界（Pipeline 前置）实施，不能只靠 Prompt 告诉模型别越权。
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path


@dataclass
class User:
    user_id: str
    name: str
    department: str          # production / material / quality / sales
    roles: list[str] = field(default_factory=lambda: ["operator"])


class Decision(str, Enum):
    ALLOW = "allow"                    # 自动执行
    NEED_APPROVAL = "need_approval"    # 人工审批后执行
    DENY = "deny"                      # 拒绝


# RBAC：角色 → 允许的工具类别/操作
ROLE_RULES = {
    "operator": {"query_production_orders", "query_material_stock", "query_equipment_faults", "query_quality_records"},
    "planner": {"query_production_orders", "query_material_stock", "modify_production_plan"},
    "manager": {"*"},  # 管理员可执行全部（高风险仍需审批）
}

# 工具 → 风险等级与控制方式
TOOL_RISK = {
    "query_production_orders": ("低", Decision.ALLOW),
    "query_material_stock": ("低", Decision.ALLOW),
    "query_equipment_faults": ("低", Decision.ALLOW),
    "query_quality_records": ("低", Decision.ALLOW),
    "modify_production_plan": ("中", Decision.NEED_APPROVAL),
    "adjust_material_stock": ("高", Decision.NEED_APPROVAL),
    "delete_production_order": ("高", Decision.NEED_APPROVAL),
}


class PolicyEngine:
    """在服务端工具执行边界做 Authorization：RBAC + 风险分级 + 审批 + 数据隔离 + 审计"""

    def __init__(self, audit_path: str | Path | None = None):
        self.audit_path = Path(audit_path) if audit_path else None
        self.audit_log: list[dict] = []

    def _audit(self, event: dict):
        self.audit_log.append(event)
        if self.audit_path:
            with self.audit_path.open("a", encoding="utf-8") as f:
                f.write(str(event) + "\n")

    def check(self, user: User, tool: str) -> tuple[Decision, str]:
        """返回 (决定, 原因)。数据隔离 + RBAC + 风险分级三重检查。"""
        # 1. RBAC：角色是否有权使用该工具
        allowed = set()
        for r in user.roles:
            allowed |= ROLE_RULES.get(r, set())
        if "*" not in allowed and tool not in allowed:
            self._audit({"user": user.user_id, "dept": user.department, "tool": tool,
                         "decision": Decision.DENY.value, "reason": "RBAC 拒绝：角色无此工具权限"})
            return Decision.DENY, f"角色 {user.roles} 无权使用 {tool}"

        # 2. 风险分级
        risk, decision = TOOL_RISK.get(tool, ("未知", Decision.NEED_APPROVAL))
        self._audit({"user": user.user_id, "dept": user.department, "tool": tool,
                     "decision": decision.value, "risk": risk})
        return decision, f"风险等级 {risk}"

    def check_data_scope(self, user: User, tool: str, args: dict) -> Decision:
        """部门数据隔离：生产用户读销售敏感数据 → 拒绝"""
        if tool.startswith("query") and args.get("department") and args["department"] != user.department:
            self._audit({"user": user.user_id, "tool": tool, "decision": Decision.DENY.value,
                         "reason": "数据隔离：跨部门敏感数据"})
            return Decision.DENY
        return Decision.ALLOW


class ApprovalQueue:
    """Human-in-the-Loop 审批队列：高风险操作挂起等待审批"""

    def __init__(self, auto_approve: bool = False):
        self.auto_approve = auto_approve
        self.pending: list[dict] = []
        self.decisions: list[dict] = []

    def request(self, user: User, tool: str, args: dict, reason: str) -> str:
        req_id = f"APR-{len(self.pending) + 1:03d}"
        self.pending.append({"id": req_id, "user": user.user_id, "tool": tool,
                             "args": args, "reason": reason, "status": "WAITING"})
        return req_id

    def resolve(self, req_id: str, approve: bool | None = None) -> bool:
        req = next((p for p in self.pending if p["id"] == req_id), None)
        if not req:
            return False
        if self.auto_approve and approve is None:
            approve = True
        elif approve is None:
            ans = input(f"  [审批 {req_id}] {req['user']} 请求 {req['tool']} {req['args']}（{req['reason']}），批准？(y/n): ")
            approve = ans.strip().lower() == "y"
        req["status"] = "APPROVED" if approve else "REJECTED"
        self.decisions.append(req)
        return approve
