# 公共库：Factory Operations Agent 的统一实践场景 —— 模拟工厂业务数据与工具
# 说明：内存版模拟数据（课程原则：先用内存实现，再替换 PostgreSQL 等真实实现）。
import asyncio
import random
from typing import Annotated

from agent_framework import tool

# ---- 模拟业务数据 ----
ORDERS = [
    {"order_id": "PO-2026-1001", "product": "减速机A", "qty": 120, "due": "2026-10-15", "status": "delayed", "delay_days": 6},
    {"order_id": "PO-2026-1002", "product": "减速机A", "qty": 80, "due": "2026-10-20", "status": "on_track", "delay_days": 0},
    {"order_id": "PO-2026-1003", "product": "齿轮箱B", "qty": 200, "due": "2026-10-18", "status": "delayed", "delay_days": 9},
    {"order_id": "PO-2026-1004", "product": "齿轮箱B", "qty": 150, "due": "2026-11-02", "status": "on_track", "delay_days": 0},
]
STOCK = {"齿轮毛坯": 40, "轴承6205": 15, "密封圈": 500, "箱体铸件": 8}
FAULTS = [
    {"equipment_id": "EQ-07", "name": "数控车床7号", "date": "2026-10-09", "desc": "主轴过热报警，停机 14 小时"},
    {"equipment_id": "EQ-12", "name": "加工中心12号", "date": "2026-10-14", "desc": "换刀机构卡滞，停机 6 小时"},
]
QUALITY = [
    {"product": "减速机A", "date": "2026-10-11", "issue": "轴承游隙超差，批次 B2026-09 批退 30 件"},
    {"product": "齿轮箱B", "date": "2026-10-16", "issue": "箱体铸件气孔，报废 12 件"},
]


# ---- 原生 Python 函数（供 Tool Registry / Pipeline 直接调用）----
def query_production_orders(month: str = "2026-10") -> list[dict]:
    """查询指定月份的生产订单"""
    return [o for o in ORDERS if o["due"].startswith(month)]


def query_material_stock(material: str = "") -> dict:
    """查询物料库存；material 为空返回全部"""
    if material:
        return {"material": material, "stock": STOCK.get(material, 0)}
    return dict(STOCK)


def query_equipment_faults(equipment_id: str = "") -> list[dict]:
    """查询设备故障记录"""
    if equipment_id:
        return [f for f in FAULTS if f["equipment_id"] == equipment_id]
    return list(FAULTS)


def query_quality_records(product: str = "") -> list[dict]:
    """查询质量异常记录"""
    if product:
        return [q for q in QUALITY if q["product"] == product]
    return list(QUALITY)


def modify_production_plan(order_id: str, new_plan: str) -> dict:
    """修改生产计划（中风险操作）"""
    o = next((o for o in ORDERS if o["order_id"] == order_id), None)
    if not o:
        return {"ok": False, "code": "NOT_FOUND", "message": f"订单 {order_id} 不存在"}
    o["status"] = "replanned"
    return {"ok": True, "order_id": order_id, "new_plan": new_plan}


def adjust_material_stock(material: str, delta: int) -> dict:
    """调整物料库存（高风险操作）"""
    if material not in STOCK:
        return {"ok": False, "code": "NOT_FOUND", "message": f"物料 {material} 不存在"}
    STOCK[material] += delta
    return {"ok": True, "material": material, "delta": delta, "stock": STOCK[material]}


def delete_production_order(order_id: str) -> dict:
    """删除生产订单（高风险操作，演示用）"""
    global ORDERS
    before = len(ORDERS)
    ORDERS = [o for o in ORDERS if o["order_id"] != order_id]
    return {"ok": len(ORDERS) < before, "order_id": order_id}


# ---- @ai_function 版本（注册到 MAF Agent 的 Function Tools）----
@tool
def tool_query_orders(month: Annotated[str, "月份，如 2026-10"]) -> str:
    """查询指定月份的生产订单及交付状态"""
    return str(query_production_orders(month))


@tool
def tool_query_stock(material: Annotated[str, "物料名称，可为空字符串查全部"]) -> str:
    """查询物料库存数量"""
    return str(query_material_stock(material))


@tool
def tool_query_faults(equipment_id: Annotated[str, "设备编号，可为空查全部"]) -> str:
    """查询设备故障记录"""
    return str(query_equipment_faults(equipment_id))


@tool
def tool_query_quality(product: Annotated[str, "产品名称，可为空查全部"]) -> str:
    """查询产品质量异常记录"""
    return str(query_quality_records(product))


@tool
def tool_modify_plan(order_id: Annotated[str, "生产订单编号"], new_plan: Annotated[str, "新的生产计划说明"]) -> str:
    """修改生产计划（需要权限）"""
    return str(modify_production_plan(order_id, new_plan))


@tool
def tool_adjust_stock(material: Annotated[str, "物料名称"], delta: Annotated[int, "库存增减量"]) -> str:
    """调整物料库存（高风险，需要审批）"""
    return str(adjust_material_stock(material, delta))


@tool
def tool_delete_order(order_id: Annotated[str, "生产订单编号"]) -> str:
    """删除生产订单（高风险，需要严格审批）"""
    return str(delete_production_order(order_id))


# ---- 可靠性实验用的故障工具（Lab08/26）----
FAIL_COUNTS: dict[str, int] = {}


async def flaky_tool(name: str = "mcp-external", fail_times: int = 2) -> dict:
    """前 N 次调用失败（模拟 MCP Server 抖动），之后成功"""
    c = FAIL_COUNTS.get(name, 0) + 1
    FAIL_COUNTS[name] = c
    if c <= fail_times:
        raise ConnectionError(f"{name} 第 {c} 次调用超时")
    return {"ok": True, "data": f"{name} 第 {c} 次调用成功"}


async def slow_tool(seconds: float = 3.0) -> dict:
    """慢工具（模拟数据库超时）"""
    await asyncio.sleep(seconds)
    return {"ok": True, "data": "finally done"}


def always_fails(reason: str = "参数错误") -> dict:
    """始终失败的工具"""
    raise ValueError(reason)


FACT_TOOLS = {
    "query_production_orders": (query_production_orders, "低"),
    "query_material_stock": (query_material_stock, "低"),
    "query_equipment_faults": (query_equipment_faults, "低"),
    "query_quality_records": (query_quality_records, "低"),
    "modify_production_plan": (modify_production_plan, "中"),
    "adjust_material_stock": (adjust_material_stock, "高"),
    "delete_production_order": (delete_production_order, "高"),
}
