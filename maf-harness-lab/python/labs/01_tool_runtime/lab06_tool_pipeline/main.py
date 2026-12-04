# Lab06 Tool Invocation Pipeline
# 目标：实现标准工具执行管线：Resolve→Validate→Execute→Normalize→Log
# 原理：Agent 拿到的永远是一致的 {ok, tool, code, data} 结构；错误码化，
#       工具执行上下文与日志可审计
# MAF 组件：无（纯 harness 层）；执行结果可回传给 agent.run 继续
# 运行：uv run labs/01_tool_runtime/lab06_tool_pipeline/main.py
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from shared.pipeline import ToolPipeline  # noqa: E402
from shared.registry import ToolRegistry, ToolSpec  # noqa: E402
from shared.tools import FACT_TOOLS, always_fails  # noqa: E402
from shared.tracing import TraceCollector  # noqa: E402


async def main():
    reg = ToolRegistry()
    for name, (fn, risk) in FACT_TOOLS.items():
        reg.register(ToolSpec(name=name, fn=fn, category="function", risk=risk))
    reg.register(ToolSpec(name="always_fails", fn=always_fails, category="custom", description="始终失败的工具"))
    pipe = ToolPipeline(reg, timeout=2.0)
    trace = TraceCollector(task_id="lab06-pipeline")

    cases = [
        ("query_production_orders", {"month": "2026-10"}, "正常调用"),
        ("query_material_stock", {}, "缺参数但有默认值 → 仍可执行"),
        ("query_material_stock", {"unknown_param": 1}, "未知参数 → VALIDATION_ERROR"),
        ("nonexistent_tool", {}, "NOT_FOUND"),
        ("always_fails", {"reason": "参数错误"}, "EXECUTION_ERROR（错误码化）"),
        ("query_equipment_faults", {"equipment_id": "EQ-07"}, "结构化结果"),
    ]
    for tool, args, note in cases:
        r = await pipe.invoke(tool, args, trace=trace)
        print(f"[{note}]\n  {r.normalized()}\n  耗时 {r.duration_ms:.1f}ms\n")

    print("[执行日志]（工具调用日志可审计）")
    for r in pipe.log:
        print(f"  {r.tool:<28s} ok={r.ok} code={r.code}")

    print("\n[管线 vs 直调] 直调工具返回原始类型；管线返回统一结构 —— Agent 端处理逻辑因此恒定。")
    print(trace.render_tree())


if __name__ == "__main__":
    asyncio.run(main())
