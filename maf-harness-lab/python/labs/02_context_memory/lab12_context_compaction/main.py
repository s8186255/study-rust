# Lab12 Context Compaction
# 目标：长任务上下文管理——Token 统计、窗口预算、历史压缩、关键事实保留、一致性校验
# 原理：不能简单截断最早消息（会丢任务目标/业务约束/关键事实）；
#       正确做法：固定保留目标与约束 + 折叠工具结果为摘要 + 完整保留最近 N 条
# 组件：shared.context.compact_history / check_consistency
# 运行：uv run labs/02_context_memory/lab12_context_compaction/main.py
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from shared.context import check_consistency, compact_history, estimate_tokens  # noqa: E402


def simulate_30_calls() -> list[dict]:
    """模拟一个生产异常分析任务的 30 次模型调用历史"""
    msgs = [{"role": "user", "content": "分析本月减速机A交付延期的主要原因 [constraint] 报告必须给出改进建议且不外泄销售数据"}]
    for i in range(1, 29):
        if i % 3 == 1:
            msgs.append({"role": "user", "content": f"继续第 {i} 步分析"})
        msgs.append({"role": "assistant", "content": f"调用工具 query_xxx(第{i}步)…" if i % 3 != 2 else f"中间结论 {i}"})
        msgs.append({"role": "tool", "content": f"Observation: 查询结果共 {i * 7} 条记录，含明细数据…" * 3})
    msgs.append({"role": "assistant", "content": "已收集全部数据"})
    return msgs


def main():
    history = simulate_30_calls()
    budget = 600
    before = sum(estimate_tokens(str(m["content"])) for m in history)
    print(f"[压缩前] {len(history)} 条消息 ≈ {before} tokens（预算 {budget}）")

    compacted, stat = compact_history(history, budget_tokens=budget, keep_recent=4)
    after = sum(estimate_tokens(str(m["content"])) for m in compacted)
    print(f"[压缩后] {len(compacted)} 条消息 ≈ {after} tokens；折叠 {stat['compressed']} 条旧记录")

    goal = history[0]["content"]
    ok = check_consistency(goal, compacted)
    print(f"\n[一致性测试] 任务目标保留: {ok}；约束保留: {'[constraint]' in str(compacted)}")

    print("\n[压缩策略清单]（对照 Lab 要求）")
    for item in ["Token 统计（estimate_tokens）", "窗口预算（budget）", "历史消息压缩（折叠为摘要）",
                 "工具结果摘要（Observation→一行）", "关键事实保留（目标+约束固定保留）",
                 "任务状态保留（状态在 TaskState 不在 Prompt，见 Lab15）",
                 "一致性测试（check_consistency）"]:
        print(f"  ✔ {item}")

    bad = history[len(history) // 2:]  # 反例：简单截断
    print(f"\n[反例] 简单截断最早消息 → 目标丢失: {check_consistency(goal, bad) is False}（禁止）")


if __name__ == "__main__":
    main()
