# MAF Harness Engineering Lab（Python 版）

基于 **Microsoft Agent Framework (MAF)** 的 Agent Harness 培训实验集：**7 Modules / 30 Labs**，全部为命令行程序（无 Web 服务），对应课程文档 `72 MAF-Harness Lab.md`。

> 核心目标：基于 MAF，逐步掌握 Harness 的组成、运行机制、扩展方式与工程化设计，最终形成一套适合工业企业场景的 Agent Runtime。

## 运行

```powershell
cd maf-harness-lab\python
uv sync                                  # 安装依赖（首次）
uv run labs/00_foundation/lab01_agent_vs_harness/main.py
uv run labs/06_industrial_harness/lab30_capstone/main.py --auto
```

- 模型端点配置在根目录 `config.json`（base_url / model / api_key），所有 lab 自动向上查找
- 纯机制类 lab（Lab05/06/08/09/11/12/13/14/16/17/18/20/23/24/25/26/27/28/29）不依赖模型即可运行
- 模型依赖类 lab（Lab01/02/04/10/13 部分/19/21/22/30）在端点不可用时有兜底输出或友好提示

## 目录

```
python/
├── shared/                       # 公共库（所有 lab 复用）
│   ├── config.py                 #   模型配置与客户端工厂
│   ├── tracing.py                #   Trace / Metrics（Lab02/23/24）
│   ├── tools.py                  #   Factory 场景模拟数据与工具（@ai_function）
│   ├── registry.py               #   Tool Registry（Lab05）
│   ├── pipeline.py               #   工具执行管线：校验/超时/重试/熔断/幂等（Lab06/08）
│   ├── policy.py                 #   RBAC/审批/数据隔离/审计（Lab07/28）
│   ├── context.py                #   Context Assembly 与 Compaction（Lab09/12）
│   ├── memory.py                 #   五类记忆引擎（Lab11/15）
│   ├── skills.py                 #   Skill Registry（Lab13）
│   ├── task_runtime.py           #   Task 状态机/Checkpoint/恢复（Lab14-18）
│   └── agents.py                 #   MAF Agent 组装件 + ContextProvider
└── labs/
    ├── 00_foundation/            # M1 Harness Fundamentals（Lab01-04）
    ├── 01_tool_runtime/          # M2 Tool Execution Runtime（Lab05-08）
    ├── 02_context_memory/        # M3 Context & Memory（Lab09-13）
    ├── 03_task_runtime/          # M4 Task Runtime & Reliability（Lab14-18）
    ├── 04_orchestration/         # M5 Control & Orchestration（Lab19-22）
    ├── 05_observability/         # M6 Observability & Evaluation（Lab23-26）
    └── 06_industrial_harness/    # M7 Industrial Capstone（Lab27-30）
```

## 统一实践场景

**Factory Operations Agent**：分析本月生产交付延期情况 → 查询订单/库存/设备/质量 → 生成报告。
所有工具为内存模拟（课程原则：先用内存实现，再替换 PostgreSQL/Qdrant/Neo4j/Orleans）。

## 五条技术原则

| 原则 | 落实 |
| --- | --- |
| Understand before use | Lab03 手写 Agent Loop 后才用内置循环 |
| Extend before rebuild | 只扩展 shared/ 引擎，不重复实现 MAF 能力 |
| State is explicit | TaskState 显式持久化（Lab15），不靠 Prompt |
| Execution is observable | Trace 贯穿（Lab02/23/24） |
| Failure is expected | 每个 Lab 都有失败场景（Lab08/26） |

## Python 版与 C# 课程文档的对应差异

| 课程文档 | Python 实现 |
| --- | --- |
| Orleans 分布式（Lab18/29） | asyncio Grain 替身（TaskGrain/ToolExecutionGrain + 存档激活） |
| PostgreSQL/Qdrant/Neo4j | JSON 存档 + 关键词检索 + 邻接表（接口预留） |
| Elsa 工作流 | 未引入（编排由 MAF Workflow 承担） |
| OpenTelemetry 后端 | 轻量 TraceCollector（span 树同构，可导出 OTel） |
