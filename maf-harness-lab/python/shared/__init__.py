"""shared —— MAF Harness Lab 公共库。

所有 30 个 Lab 复用本包：配置、工厂场景工具、工具注册/管线/策略、
上下文/记忆/技能引擎、任务运行时、追踪与指标。
"""
# Windows 控制台默认 cp1252/cp936，统一改 UTF-8 避免中文打印报错
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
