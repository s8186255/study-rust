# 公共库：Tool Registry（Lab05）—— 工具元数据、分类、按用户/部门过滤、动态注册注销
from __future__ import annotations

import inspect
from dataclasses import dataclass, field
from typing import Callable


@dataclass
class ToolSpec:
    name: str
    fn: Callable
    category: str = "general"          # function / mcp / database / enterprise / custom
    description: str = ""
    risk: str = "低"                    # 低 / 中 / 高
    version: str = "1.0.0"
    departments: list[str] = field(default_factory=lambda: ["*"])  # 可见部门
    mcp_server: str | None = None      # MCP 工具标注来源 server

    def signature_params(self) -> list[str]:
        return list(inspect.signature(self.fn).parameters)

    def json_schema_hint(self) -> dict:
        return {"name": self.name, "params": self.signature_params(), "description": self.description}


class ToolRegistry:
    """统一工具注册中心：Agent 不需要在代码里硬编码全部工具，按身份动态发现"""

    def __init__(self):
        self._tools: dict[str, ToolSpec] = {}

    def register(self, spec: ToolSpec) -> ToolSpec:
        self._tools[spec.name] = spec
        return spec

    def unregister(self, name: str) -> bool:
        return self._tools.pop(name, None) is not None

    def get(self, name: str) -> ToolSpec | None:
        return self._tools.get(name)

    def list(self) -> list[ToolSpec]:
        return list(self._tools.values())

    def filtered_for(self, department: str = "*", categories: list[str] | None = None) -> list[ToolSpec]:
        """按用户部门 + 分类过滤（RBAC 的工具可见性）"""
        out = []
        for t in self._tools.values():
            if "*" not in t.departments and department not in t.departments:
                continue
            if categories and t.category not in categories:
                continue
            out.append(t)
        return out

    def summary(self) -> str:
        rows = [f"  {t.name:<28s} cat={t.category:<10s} risk={t.risk} v{t.version} params={t.signature_params()}"
                for t in self._tools.values()]
        return "ToolRegistry:\n" + "\n".join(rows)
