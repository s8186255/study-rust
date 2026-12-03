# Lab05 Tool Registry
# 目标：实现统一工具注册中心——元数据、JSON Schema、分类、动态注册注销、按部门过滤
# 原理：Function Tool（本地实现）与 MCP Tool（外部 Server 提供）都能注册到同一 Registry；
#       Agent 不硬编码工具，按身份动态发现
# MAF 组件：@ai_function（Function Tool）、MCPStdioTool（MCP Tool，注册时登记来源）
# 运行：uv run labs/01_tool_runtime/lab05_tool_registry/main.py
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from shared.registry import ToolRegistry, ToolSpec  # noqa: E402
from shared.tools import (FACT_TOOLS, tool_delete_order, tool_modify_plan,  # noqa: E402
                          tool_query_orders, tool_query_stock)


def build_registry() -> ToolRegistry:
    reg = ToolRegistry()
    # Function Tools（本地 Python 实现）
    for name, (fn, risk) in FACT_TOOLS.items():
        reg.register(ToolSpec(name=name, fn=fn, category="function", risk=risk,
                              description=fn.__doc__ or name))
    # Database Tools（模拟：未来替换 PostgreSQL 实现）
    reg.register(ToolSpec(name="query_delay_report", fn=lambda month="2026-10": {"delayed": 2, "on_track": 2},
                          category="database", risk="低", description="延迟订单报表（SQL 视图）",
                          departments=["production", "material"]))
    # Enterprise API Tools（模拟 ERP 接口）
    reg.register(ToolSpec(name="erp_get_bom", fn=lambda product="减速机A": {"product": product, "bom": ["齿轮毛坯", "轴承6205"]},
                          category="enterprise", risk="低", description="ERP 物料清单"))
    # MCP Tools（登记来源 server；真实接入见 Lab06 的 MCPStdioTool）
    reg.register(ToolSpec(name="mcp_read_file", fn=lambda path: {"path": path, "ok": True},
                          category="mcp", risk="中", description="MCP filesystem 读文件",
                          mcp_server="server-filesystem"))
    # Custom Tools
    reg.register(ToolSpec(name="notify_wechat", fn=lambda msg: {"sent": msg}, category="custom",
                          risk="低", description="企业微信通知"))
    return reg


def main():
    reg = build_registry()
    print(reg.summary())

    print("\n[动态注销] 移除 delete_production_order")
    reg.unregister("delete_production_order")

    print("\n[按部门过滤] 生产部可见工具：")
    for t in reg.filtered_for(department="production"):
        print(f"  {t.name} ({t.category}, 风险 {t.risk})")

    print("\n[按分类过滤] 仅 database/enterprise：")
    for t in reg.filtered_for(categories=["database", "enterprise"]):
        print(f"  {t.name}")

    print("\n[版本管理] query_production_orders 升级 v1.1.0（新增 delay_reason 字段）")
    spec = reg.get("query_production_orders")
    spec.version = "1.1.0"
    print(f"  → {spec.name} v{spec.version}")

    print("\n[JSON Schema 提示] 工具描述即模型选择依据：")
    print(f"  {reg.get('query_material_stock').json_schema_hint()}")

    # MAF 侧验证：Registry 过滤出的工具注册进 Agent（只给生产部订单/库存查询）
    print("\n[MAF 接线] Agent tools = filtered_for('production') 中的 function 类工具")
    allowed = [tool_query_orders, tool_query_stock, tool_modify_plan]
    print(f"  实际注入 Agent 的 ai_function 数量: {len(allowed)}")


if __name__ == "__main__":
    main()
