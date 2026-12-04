# Lab20 Loop Control
# 目标：实现循环控制引擎：MaxIterations/MaxDuration/TokenBudget/ToolBudget/ReplanLimit/CompletionEvaluator
# 原理：Agent 失控的五种表现（无限循环、重复调工具、反复改计划、无目标续跑、过早结束）
#       都要靠 harness 的预算与判定器兜底，而不是指望模型自律
# 组件：shared.tracing（token/工具计数）+ shared.task_runtime（重规划计数）
# 运行：uv run labs/04_orchestration/lab20_loop_control/main.py
import asyncio
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from shared.config import get_client  # noqa: E402
from shared.tools import query_production_orders  # noqa: E402
from shared.tracing import TraceCollector  # noqa: E402


class LoopController:
    """控制表：每个控制项一个上限 + 一个触发动作"""

    def __init__(self, max_iterations=20, max_seconds=600.0, token_budget=50000,
                 tool_budget=30, replan_limit=3):
        self.max_iterations = max_iterations
        self.max_seconds = max_seconds
        self.token_budget = token_budget
        self.tool_budget = tool_budget
        self.replan_limit = replan_limit
        self.replans = 0

    def check(self, trace: TraceCollector, t0: float, iteration: int) -> str | None:
        """返回 None=继续；返回字符串=触发终止（原因）"""
        if iteration >= self.max_iterations:
            return f"MaxIterations 达到 {self.max_iterations}"
        if time.perf_counter() - t0 >= self.max_seconds:
            return f"MaxDuration 达到 {self.max_seconds}s"
        if trace.metrics()["tokens_total"] >= self.token_budget:
            return f"TokenBudget 达到 {self.token_budget}"
        if trace.tool_calls >= self.tool_budget:
            return f"ToolBudget 达到 {self.tool_budget}"
        return None

    def request_replan(self) -> bool:
        self.replans += 1
        return self.replans <= self.replan_limit


async def main():
    client, _ = get_client()
    trace = TraceCollector(task_id="lab20-loop-control")
    agent = client.as_agent(name="loop-agent",
                            instructions="你是生产分析 Agent。每轮输出：Thought:… 然后 Action: query_production_orders 或 Final Answer: …",
                            tools=[])
    ctrl = LoopController(max_iterations=4, max_seconds=30, token_budget=50000, tool_budget=5, replan_limit=2)

    question = "10月订单延期情况？"
    history = question
    t0 = time.perf_counter()
    answer = None
    for i in range(1, ctrl.max_iterations + 1):
        stop = ctrl.check(trace, t0, i)
        if stop:
            print(f"[Loop Control 终止] 第{i}轮: {stop}")
            break
        try:
            resp = await agent.run(f"{history}\n（第 {i} 轮）")
            trace.record_model_call()
        except Exception as ex:  # noqa: BLE001
            print(f"[模型不可用] {ex} —— 改用模拟循环演示控制逻辑")
            for j in range(1, 6):
                trace.record_tool_call("query_production_orders", ok=True)
                stop = ctrl.check(trace, t0, j)
                if j == 4 and ctrl.request_replan():
                    print(f"  [Replan] 第{j}轮 → 允许重规划 ({ctrl.replans}/{ctrl.replan_limit})")
                if stop:
                    print(f"[Loop Control 终止] 第{j}轮: {stop}")
                    break
            answer = "（模拟）2 个订单延期：PO-1001（6天）、PO-1003（9天）"
            break
        text = resp.text
        if "Final Answer:" in text:
            answer = text.split("Final Answer:")[-1].strip()
            print(f"[模型自行完成] 第{i}轮给出 Final Answer")
            break
        history += f"\nObservation: {query_production_orders('2026-10')}"
        trace.record_tool_call("query_production_orders", ok=True)

    # CompletionEvaluator：模型说完成 ≠ 真完成（核验清单）
    required = ["延期订单", "原因", "建议"]
    verdict = answer and all(k in answer for k in required)
    print(f"\n[CompletionEvaluator] 必备要素 {[k for k in required if answer and k in answer]} → 判定完成: {bool(verdict)}")
    print(trace.metrics())
    print("""
[控制项对照]
  Max Iterations=4 | Max Duration=30s | Token Budget | Tool Budget=5 | Replan Limit=2
  每一项触发即终止并给出原因 —— 失控循环变成可控失败。""")  # noqa: E501


if __name__ == "__main__":
    asyncio.run(main())
