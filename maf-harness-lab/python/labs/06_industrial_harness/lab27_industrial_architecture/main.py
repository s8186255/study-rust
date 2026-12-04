# Lab27 Industrial Harness Architecture
# 目标：形成正式架构文档——明确哪些能力由 MAF 提供、哪些由自己扩展、哪些由基础设施承担
# 原理：最终不是学会使用一个 Harness，而是基于 MAF 开发属于自己平台的 Harness
# 运行：uv run labs/06_industrial_harness/lab27_industrial_architecture/main.py
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

ARCHITECTURE = """
============================================================================
        Industrial Agent Harness —— 分层架构（Lab27 交付：架构文档）
============================================================================

[Layer 5] Industrial Agent Applications
          生产管理 / 质量分析 / 设备维护 / 销售分析
────────────────────────────────────────────────────────────────────────────
[Layer 4] MAF Harness Layer（本课程 30 个 Lab 逐层构建）
          Agent Runtime      → M1 组合（Lab04）
          Tool Runtime       → M2 注册/管线/策略/可靠性（Lab05-08）
          Context Engine     → M3 装配/Provider/记忆/压缩/Skill（Lab09-13）
          Task Runtime       → M4 生命周期/状态/检查点/后台/恢复（Lab14-18）
          Policy Engine      → M2/M7 RBAC+审批+审计（Lab07/28）
          Skill Runtime      → M3 技能注册与绑定（Lab13）
          Evaluation Engine  → M6 评估与故障分析（Lab25-26）
          Orchestrations     → M5 Handoff/Multi-Agent（Lab21-22，MAF 提供）
────────────────────────────────────────────────────────────────────────────
[Layer 3] Framework
          MAF：Agent / Workflow / 编排 / MCP / ContextProvider（API 对齐 .NET）
          Orleans（.NET）/ 分布式运行（Python 侧以 asyncio+存档替身，Lab18/29）
          Elsa：业务工作流（按场景引入）
────────────────────────────────────────────────────────────────────────────
[Layer 2] Infrastructure
          PostgreSQL（Task/Long-term Memory）  Qdrant（Semantic Memory）
          Neo4j（Relational Memory）          MCP（工具协议）
          LLM Provider（可插拔）              OpenTelemetry（可观测）
────────────────────────────────────────────────────────────────────────────
[责任边界]
  MAF 提供    : 模型交互、工具调用循环、上下文扩展点、编排模式
  自己扩展    : Tool/Task/Policy/Skill/Evaluation 各引擎（shared/ 库即雏形）
  基础设施承担: 持久化、向量检索、图查询、分布式、追踪后端
============================================================================
"""


def main():
    print(ARCHITECTURE)
    print("[核对清单] 本仓库 shared/ 与架构的映射：")
    mapping = {
        "config.py + agents.py": "Agent Runtime（引擎层）",
        "tools.py + registry.py + pipeline.py": "Tool Runtime",
        "context.py + memory.py": "Context Engine / Memory Engine",
        "skills.py": "Skill Runtime",
        "task_runtime.py": "Task Runtime（Checkpoint/恢复）",
        "policy.py": "Policy Engine",
        "tracing.py": "Evaluation/Observability 基座",
    }
    for k, v in mapping.items():
        print(f"  shared/{k:<42s} → {v}")


if __name__ == "__main__":
    main()
