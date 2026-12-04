# Lab09 Context Assembly
# 目标：为一次模型调用动态组装上下文——不同用户/部门/任务得到不同的 Context
# 原理：一次调用需要的上下文是分层结构（系统指令/用户/部门/任务/历史/知识/工具/状态），
#       装配时有预算约束，按优先级取舍
# 组件：shared.context.ContextBuilder
# 运行：uv run labs/02_context_memory/lab09_context_assembly/main.py
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from shared.context import ContextBuilder, estimate_tokens  # noqa: E402
from shared.registry import ToolRegistry, ToolSpec  # noqa: E402
from shared.tools import FACT_TOOLS  # noqa: E402


def assemble(user: str, dept: str, task: str, budget: int) -> None:
    reg = ToolRegistry()
    for name, (fn, risk) in FACT_TOOLS.items():
        reg.register(ToolSpec(name=name, fn=fn, category="function"))

    tools_desc = "\n".join(f"- {t.name}: {t.description}" for t in reg.filtered_for(dept))
    knowledge = {
        "production": "EQ-07 主轴过热与 PO-2026-1001 延期相关；轴承6205 安全库存 50",
        "material": "齿轮毛坯 40 件、轴承6205 15 件（低于安全库存）；箱体铸件 8 件告急",
        "quality": "减速机A 批次 B2026-09 轴承游隙超差批退 30 件",
    }.get(dept, "")

    builder = ContextBuilder(budget=budget)
    builder.add("system_instructions", "你是工厂运营 Agent，回答必须基于工具数据并标注来源，禁止编造。", priority=100)
    builder.add("agent_profile", f"角色：{dept} 部门运营分析助手，输出为结构化分析短文。", priority=90)
    builder.add("user_context", f"用户 {user}，{dept} 部门，数据权限仅限本部门。", priority=95)
    builder.add("task_context", f"当前任务: {task}", priority=92)
    builder.add("available_tools", f"可用工具（已按权限过滤）:\n{tools_desc}", priority=70)
    builder.add("knowledge", f"企业知识:\n{knowledge}", priority=60)
    builder.add("conversation_history", "（多轮对话历史占位，越长越先被裁剪）" * 3, priority=30)
    builder.add("extra_elastic", "可牺牲的低价值信息" * 20, priority=5)

    text, dropped = builder.build()
    print(f"\n===== 用户={user} 部门={dept} 预算={budget} tokens =====")
    print(f"实际装配 {estimate_tokens(text)} tokens；被裁剪: {dropped}")
    print(text[:600])
    print("…")


def main():
    # 不同身份 → 不同上下文（工具列表、知识都不同）
    assemble("张工", "production", "分析本月生产交付延期情况", 1200)
    assemble("刘工", "material", "评估物料缺口对交付的影响", 600)  # 小预算 → 弹性内容被裁
    print("\n[关键点] Context Assembly 是 harness 的每次调用的第一步：谁、在哪个部门、做什么任务，")
    print("决定模型看到什么；预算不足时按 priority 从低到高丢弃，系统指令永不丢弃。")


if __name__ == "__main__":
    main()
