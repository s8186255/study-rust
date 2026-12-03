# 公共库：Context Assembly 与 Compaction（Lab09/12）—— 上下文装配、窗口预算、压缩恢复
from dataclasses import dataclass, field


def estimate_tokens(text: str) -> int:
    """粗略 token 估算：中文约 2 字符/token，英文约 4 字符/token"""
    return max(1, len(text) // 2)


@dataclass
class ContextSection:
    name: str           # system_instructions / user_context / task_context / history / knowledge ...
    content: str
    priority: int = 50  # 越大越关键，预算不足时最后被裁剪（0 最先丢弃）
    tokens: int = 0


class ContextBuilder:
    """统一上下文结构（Agent Context）：
    System Instructions / Agent Profile / User Context / Department Context /
    Task Context / Conversation History / Retrieved Knowledge / Tools / Execution State
    """

    def __init__(self, budget: int = 2000):
        self.budget = budget
        self.sections: list[ContextSection] = []

    def add(self, name: str, content: str, priority: int = 50) -> "ContextBuilder":
        self.sections.append(ContextSection(name, content, priority, estimate_tokens(content)))
        return self

    def build(self) -> tuple[str, list[str]]:
        """按优先级从高到低装入预算，返回 (拼接文本, 被裁掉的 section 名)"""
        kept, dropped, used = [], [], 0
        for s in sorted(self.sections, key=lambda x: -x.priority):
            if used + s.tokens <= self.budget:
                kept.append(s)
                used += s.tokens
            else:
                dropped.append(s.name)
        text = "\n\n".join(f"### {s.name}\n{s.content}" for s in kept)
        return text, dropped


def compact_history(messages: list[dict], budget_tokens: int, keep_recent: int = 4) -> tuple[list[dict], dict]:
    """上下文压缩（Lab12）：
    不能简单截断最早消息——先固定保留：任务目标(第一条 user) + 业务约束(标记 constraint)；
    中间旧的工具结果折叠为摘要；最近 keep_recent 条完整保留。
    返回 (压缩后消息, 统计信息)
    """
    before = sum(estimate_tokens(str(m.get("content", ""))) for m in messages)
    if before <= budget_tokens:
        return messages, {"before": before, "after": before, "compressed": 0}

    goal = messages[0] if messages and messages[0].get("role") == "user" else None
    constraints = [m for m in messages[1:-keep_recent]
                   if m.get("role") == "user" or "[constraint]" in str(m.get("content", ""))]
    middle = [m for m in messages[1:-keep_recent]
              if m is not goal and m not in constraints]
    recent = messages[-keep_recent:]

    # 工具结果折叠成摘要行
    summaries = []
    for m in middle:
        c = str(m.get("content", ""))
        if m.get("role") == "tool" or c.startswith("Observation"):
            summaries.append(f"Observation(摘要): {c[:60]}…")
        else:
            summaries.append(f"{m.get('role')}: {c[:60]}…")

    out = ([goal] if goal else []) + constraints + [
        {"role": "system", "content": "[历史摘要] " + " | ".join(summaries)}
    ] + recent
    after = sum(estimate_tokens(str(m.get("content", ""))) for m in out)
    return out, {"before": before, "after": after, "compressed": len(middle)}


def check_consistency(original_goal: str, compacted: list[dict]) -> bool:
    """压缩前后信息一致性测试：任务目标必须完整保留"""
    joined = " ".join(str(m.get("content", "")) for m in compacted)
    return original_goal in joined
