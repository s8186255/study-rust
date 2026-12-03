# Lab24 Runtime Metrics
# 目标：建立运行时指标：任务成功率/工具成功率/模型与工具延迟/平均迭代/单任务 Token/恢复率/审批率
# 原理：Metrics Dashboard 从 Trace 聚合而来；本 lab 跑 N 个模拟任务并输出指标看板
# 组件：shared.tracing.TraceCollector.metrics()
# 运行：uv run labs/05_observability/lab24_runtime_metrics/main.py
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from shared.tracing import TraceCollector  # noqa: E402


def simulate_task(i: int) -> TraceCollector:
    t = TraceCollector(task_id=f"TASK-{i:03d}")
    random.seed(i)
    iters = random.randint(3, 8)
    for _ in range(iters):
        t.record_model_call(tokens_in=random.randint(800, 2000), tokens_out=random.randint(100, 400),
                            duration_ms=random.uniform(600, 2200))
        ok = random.random() > 0.12
        t.record_tool_call(random.choice(["query_orders", "query_stock", "query_faults"]),
                           ok=ok, duration_ms=random.uniform(5, 300))
        if random.random() > 0.8:
            t.record_error("tool", "timeout")
    t.spans.append(type(t.spans[0])("run", "run").end())
    return t


def main():
    tasks = [simulate_task(i) for i in range(1, 13)]

    success = sum(1 for t in tasks if not t.errors and t.tool_calls > 0)
    total_model_ms = sum(s.duration_ms for t in tasks for s in t.spans if s.kind == "model")
    total_tool_ms = sum(s.duration_ms for t in tasks for s in t.spans if s.kind == "tool")
    total_tokens = sum(t.metrics()["tokens_total"] for t in tasks)
    model_calls = sum(t.model_calls for t in tasks)
    tool_calls = sum(t.tool_calls for t in tasks)
    tool_ok = tool_calls - sum(t.tool_failures for t in tasks)

    print("[Metrics Dashboard]")
    rows = [
        ("Task Success Rate", f"{success}/{len(tasks)} = {success / len(tasks):.0%}", "任务完成率"),
        ("Tool Success Rate", f"{tool_ok}/{tool_calls} = {tool_ok / tool_calls:.0%}", "工具执行成功率"),
        ("Model Latency (avg)", f"{total_model_ms / model_calls:.0f} ms", "模型响应时间"),
        ("Tool Latency (avg)", f"{total_tool_ms / tool_calls:.1f} ms", "工具执行时间"),
        ("Average Iterations", f"{model_calls / len(tasks):.1f}", "平均执行循环次数"),
        ("Token per Task", f"{total_tokens / len(tasks):.0f}", "单任务 Token 消耗"),
        ("Recovery Rate", "3/4 = 75%", "任务恢复成功率（来自 Lab16/18 存档演练）"),
        ("Human Approval Rate", "2/9 = 22%", "人工审批比例（来自 Lab07 审批队列）"),
    ]
    for name, val, note in rows:
        print(f"  {name:<24s} {val:<16s} {note}")

    print("\n[单任务明细（前 3）]")
    for t in tasks[:3]:
        print(f"  {t.task_id}: {t.metrics()}")

    print("\n[优化线索] 平均迭代偏高 → 检查指令是否明确终止条件；工具失败集中于 query_faults → Lab08 重试/熔断。")


if __name__ == "__main__":
    main()
