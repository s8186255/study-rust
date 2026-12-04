# 公共库：Memory Architecture（Lab11）—— 五类记忆（内存实现，课程后期替换 PostgreSQL/Qdrant/Neo4j）
import json
from pathlib import Path


class MemoryEngine:
    """不要把 Memory 简单等同于 Conversation History：
    Session Memory / Task Memory / Long-term Memory / Semantic Memory / Relational Memory
    """

    def __init__(self, persist_path: str | Path | None = None):
        self.session_memory: dict[str, list[dict]] = {}       # → Session（MAF AgentSession 管理短期对话）
        self.task_memory: dict[str, dict] = {}                # → PostgreSQL（任务进度）
        self.long_term: dict[str, dict] = {}                  # → PostgreSQL（用户长期偏好）
        self.semantic: list[dict] = []                        # → Qdrant（企业知识向量库，此处用关键词检索替代）
        self.relational: dict[str, list[str]] = {}            # → Neo4j（设备-产品-工艺关系图）
        self.persist_path = Path(persist_path) if persist_path else None

    # --- Session Memory（演示用；真实场景由 MAF AgentSession 承担）---
    def append_session(self, session_id: str, role: str, content: str):
        self.session_memory.setdefault(session_id, []).append({"role": role, "content": content})

    # --- Task Memory ---
    def set_task_state(self, task_id: str, state: dict):
        self.task_memory[task_id] = state

    def get_task_state(self, task_id: str) -> dict:
        return self.task_memory.get(task_id, {})

    # --- Long-term Memory ---
    def remember_user(self, user_id: str, key: str, value: str):
        self.long_term.setdefault(user_id, {})[key] = value

    def recall_user(self, user_id: str) -> dict:
        return self.long_term.get(user_id, {})

    # --- Semantic Memory（关键词检索近似向量检索）---
    def add_knowledge(self, text: str, meta: dict | None = None):
        self.semantic.append({"text": text, "meta": meta or {}})

    def search_knowledge(self, query: str, top_k: int = 3) -> list[dict]:
        scored = [(sum(w in d["text"] for w in query.split()) + sum(w in d["text"] for w in query), d)
                  for d in self.semantic]
        scored.sort(key=lambda x: -x[0])
        return [d for s, d in scored[:top_k] if s > 0]

    # --- Relational Memory（设备/产品/工艺关系图）---
    def add_relation(self, node: str, *related: str):
        self.relational.setdefault(node, [])
        self.relational[node].extend(r for r in related if r not in self.relational[node])

    def neighbors(self, node: str) -> list[str]:
        return self.relational.get(node, [])

    # --- 持久化（Lab15 的 State Store 用）---
    def save(self):
        if self.persist_path:
            data = {"task": self.task_memory, "long_term": self.long_term,
                    "semantic": self.semantic, "relational": self.relational}
            self.persist_path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")

    @classmethod
    def load(cls, path: str | Path) -> "MemoryEngine":
        m = cls(persist_path=path)
        p = Path(path)
        if p.exists():
            data = json.loads(p.read_text(encoding="utf-8"))
            m.task_memory = data.get("task", {})
            m.long_term = data.get("long_term", {})
            m.semantic = data.get("semantic", [])
            m.relational = data.get("relational", {})
        return m
