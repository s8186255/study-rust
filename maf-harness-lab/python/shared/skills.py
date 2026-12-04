# 公共库：Skills Runtime（Lab13）—— Skill 是"指导 Agent 如何完成任务的能力定义"，可组合多个 Tool
# Tool = 一个可调用的操作接口；Skill = 方法论 + 工具绑定 + 权限范围 + 版本。
from dataclasses import dataclass, field


@dataclass
class Skill:
    name: str
    description: str
    version: str = "1.0.0"
    instructions: str = ""                       # 注入 system 的任务方法论
    tools: list[str] = field(default_factory=list)   # 依赖的工具名（binding 到 ToolRegistry）
    departments: list[str] = field(default_factory=lambda: ["*"])
    policy: str = "auto"                         # auto / approval_required


class SkillRegistry:
    """Skill Registry：元数据、发现、按用户/部门加载、工具绑定、版本管理"""

    def __init__(self, tool_registry=None):
        self.skills: dict[str, Skill] = {}
        self.tool_registry = tool_registry

    def register(self, skill: Skill) -> Skill:
        self.skills[skill.name] = skill
        return skill

    def discover(self, query: str = "") -> list[Skill]:
        """按关键词发现技能（生产环境接入向量检索）"""
        if not query:
            return list(self.skills.values())
        return [s for s in self.skills.values() if query in s.name or query in s.description]

    def load_for(self, department: str = "*") -> list[Skill]:
        """按部门加载（Scope 控制）"""
        return [s for s in self.skills.values() if "*" in s.departments or department in s.departments]

    def resolve_tools(self, skill: Skill):
        """Skill Tool Binding：把技能声明的工具解析为可执行工具"""
        out = []
        for t in skill.tools:
            spec = self.tool_registry.get(t) if self.tool_registry else None
            out.append((t, spec is not None))
        return out

    def system_prompt_for(self, skill: Skill) -> str:
        return f"[Skill {skill.name} v{skill.version}] {skill.description}\n{skill.instructions}"
