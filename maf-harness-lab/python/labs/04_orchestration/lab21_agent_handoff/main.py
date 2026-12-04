# Lab21 Agent Handoff
# 目标：实现 Agent 交接——Production Agent 发现物料短缺后把调查任务交给 Material Agent
# 原理：Handoff 是"执行责任与任务控制权的转移"，不只是函数调用；
#       与 Agent-as-Tool 的区别：Tool 拿结果、控制权不转移；Handoff 接管对话
# MAF 组件：agent_framework.orchestrations.HandoffBuilder（参与者需开启历史持久化）
# 运行：uv run labs/04_orchestration/lab21_agent_handoff/main.py
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from shared.agents import make_agent  # noqa: E402
from shared.config import get_client  # noqa: E402

HANDOFF_PROTOCOL = """Handoff 协议要点：
  Agent Discovery : 分流员要知道有哪些专员（participants）
  Agent Routing   : 按问题域选择接管者（add_handoff 有向图）
  Context Transfer: 对话历史随控制权整体转移（历史持久化开启）
  Result Validation: 接管者的回答回到同一 Session
  Error Handling  : 无可接管者时回落到分流员"""


async def main():
    print(HANDOFF_PROTOCOL)

    client, _ = get_client()
    persistence = True
    production = make_agent(client, name="ProductionAgent",
                            instructions="你是生产订单分析专员。发现物料短缺时，必须把'物料调查'任务交给 MaterialAgent。",
                            tools=[], require_persistence=persistence)
    material = make_agent(client, name="MaterialAgent",
                          instructions="你是物料供应专员，接到交接后负责查库存、给补货建议，回答不超过 5 句。",
                          tools=[], require_persistence=persistence)
    quality = make_agent(client, name="QualityAgent",
                         instructions="你是质量专员，接到交接后负责分析批退与工序异常，回答不超过 5 句。",
                         tools=[], require_persistence=persistence)

    workflow = (
        __import__("agent_framework.orchestrations", fromlist=["HandoffBuilder"]).HandoffBuilder(
            participants=[production, material, quality])
        .with_start_agent(production)
        .add_handoff(production, [material, quality])  # Production 可转给 Material / Quality
        .add_handoff(material, [production])
        .add_handoff(quality, [production])
        .with_autonomous_mode()  # 自动交接；注释掉则每次交接需人工确认
        .build()
    )
    print("\n[Handoff 路由图] Production → Material / Quality；Material → Production；Quality → Production")

    for q in ("减速机A 订单延期了，帮我分析", "轴承6205 库存只有 15 了怎么办"):
        print(f"\n===== 用户: {q} =====")
        try:
            result = await workflow.run(q)
            for e in result:
                if e.type == "output":
                    print(f"[响应] {e.data}")
        except Exception as ex:  # noqa: BLE001
            print(f"[编排执行失败] {ex}")
            print("（本地兼容端点可能不支持连续 assistant 消息；交接协议与路由图已演示）")


if __name__ == "__main__":
    asyncio.run(main())
