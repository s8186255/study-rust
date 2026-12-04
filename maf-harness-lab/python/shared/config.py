# 公共库：统一模型配置与客户端工厂（所有 lab 共用，改 config.json 即切换模型服务）
import json
import sys
from dataclasses import dataclass
from pathlib import Path

from agent_framework.openai import OpenAIChatCompletionClient

# Windows 控制台统一 UTF-8
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")

ROOT = Path(__file__).resolve().parents[1]


@dataclass
class AgentConfig:
    base_url: str = "http://10.126.126.2:8089/v1"
    api_key: str = ""
    model: str = "gemma-4-26B-A4B"
    temperature: float = 0.7


def load_config(config_path: str | Path | None = None) -> AgentConfig:
    """从入口脚本目录向上查找 config.json（ lab 目录树中任何位置都能找到根配置）"""
    if config_path:
        path = Path(config_path)
    else:
        entry = Path(sys.argv[0]).resolve() if sys.argv and sys.argv[0] else Path.cwd()
        path = next(
            (d / "config.json" for d in [entry.parent, *entry.parent.parents] if (d / "config.json").exists()),
            ROOT / "config.json",
        )
    data = json.loads(path.read_text(encoding="utf-8"))
    return AgentConfig(
        base_url=data.get("base_url", AgentConfig.base_url),
        api_key=data.get("api_key", "") or "EMPTY",
        model=data.get("model", AgentConfig.model),
        temperature=float(data.get("temperature", AgentConfig.temperature)),
    )


def get_client(config_path: str | Path | None = None):
    """返回 (OpenAIChatCompletionClient, AgentConfig)"""
    cfg = load_config(config_path)
    client = OpenAIChatCompletionClient(model=cfg.model, api_key=cfg.api_key, base_url=cfg.base_url)
    return client, cfg


def guard_model(fn):
    """装饰器：模型调用失败时打印友好提示而不是让 lab 崩溃"""

    async def wrapper(*args, **kwargs):
        try:
            return await fn(*args, **kwargs)
        except Exception as ex:  # noqa: BLE001
            print(f"[模型调用失败] {ex}")
            print("（检查 config.json 的 base_url/model 是否可达）")
            return None

    return wrapper
