# 公共库：Task Runtime（Lab14/15/16/17/18）—— Session/Run/Task 三概念、状态机、Checkpoint、恢复
import json
import uuid
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path


class TaskStatus(str, Enum):
    CREATED = "Created"
    QUEUED = "Queued"
    RUNNING = "Running"
    WAITING_APPROVAL = "WaitingForApproval"
    WAITING_INPUT = "WaitingForInput"
    PAUSED = "Paused"
    FAILED = "Failed"
    COMPLETED = "Completed"


@dataclass
class Run:
    run_id: str
    started_at: float
    note: str = ""


@dataclass
class Task:
    task_id: str
    goal: str
    status: TaskStatus = TaskStatus.CREATED
    steps: list[dict] = field(default_factory=list)   # [{name, status, result}]
    runs: list[Run] = field(default_factory=list)
    constraints: list[str] = field(default_factory=list)
    error: str | None = None


class TaskManager:
    """Session ≠ Run ≠ Task：
    Session 是交互会话；Run 是一次执行；Task 是有目标、生命周期与结果的业务任务。
    一个 Session 可包含多个 Task，一个 Task 可包含多个 Run。
    Task State 显式持久化（State is explicit），不依赖 Prompt 或内存。
    """

    def __init__(self, checkpoint_dir: str | Path | None = None):
        self.tasks: dict[str, Task] = {}
        self.checkpoint_dir = Path(checkpoint_dir) if checkpoint_dir else None
        if self.checkpoint_dir:
            self.checkpoint_dir.mkdir(parents=True, exist_ok=True)

    def create(self, goal: str, steps: list[str], constraints: list[str] | None = None) -> Task:
        t = Task(task_id=f"TASK-{uuid.uuid4().hex[:6].upper()}", goal=goal,
                 constraints=constraints or [],
                 steps=[{"name": s, "status": "pending", "result": None} for s in steps])
        self.tasks[t.task_id] = t
        return t

    # ---- 状态机 ----
    def transition(self, task: Task, status: TaskStatus):
        task.status = status
        self.save_checkpoint(task)

    def enqueue(self, t: Task): self.transition(t, TaskStatus.QUEUED)
    def start_run(self, t: Task, note: str = ""):
        t.runs.append(Run(f"RUN-{len(t.runs) + 1:03d}", __import__("time").time(), note))
        self.transition(t, TaskStatus.RUNNING)

    def step_done(self, t: Task, step_name: str, result):
        for s in t.steps:
            if s["name"] == step_name and s["status"] != "done":
                s.update(status="done", result=result)
                return True
        return False

    def complete(self, t: Task): self.transition(t, TaskStatus.COMPLETED)
    def fail(self, t: Task, error: str):
        t.error = error
        self.transition(t, TaskStatus.FAILED)

    def pending_steps(self, t: Task) -> list[dict]:
        return [s for s in t.steps if s["status"] != "done"]

    # ---- Checkpoint & Resume ----
    def save_checkpoint(self, task: Task):
        if not self.checkpoint_dir:
            return
        data = {
            "task_id": task.task_id, "goal": task.goal, "status": task.status.value,
            "constraints": task.constraints,
            "steps": task.steps,
            "runs": [{"run_id": r.run_id, "note": r.note} for r in task.runs],
        }
        (self.checkpoint_dir / f"{task.task_id}.json").write_text(
            json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")

    def load_checkpoint(self, task_id: str) -> Task | None:
        """从存档恢复任务状态（Lab16/18：进程重启后接管）"""
        if not self.checkpoint_dir:
            return None
        p = self.checkpoint_dir / f"{task_id}.json"
        if not p.exists():
            return None
        d = json.loads(p.read_text(encoding="utf-8"))
        t = Task(task_id=d["task_id"], goal=d["goal"], status=TaskStatus(d["status"]),
                 steps=d["steps"], constraints=d["constraints"])
        t.runs = [Run(r["run_id"], 0.0, r.get("note", "")) for r in d.get("runs", [])]
        self.tasks[t.task_id] = t
        return t

    @staticmethod
    def render(task: Task) -> str:
        lines = [f"Task {task.task_id} [{task.status.value}] 目标: {task.goal}"]
        if task.constraints:
            lines.append(f"  约束: {task.constraints}")
        for s in task.steps:
            mark = "✔" if s["status"] == "done" else "◻"
            result = f" → {str(s['result'])[:40]}" if s["result"] is not None else ""
            lines.append(f"  {mark} {s['name']}{result}")
        lines.append(f"  Runs: {[r.run_id for r in task.runs]}")
        return "\n".join(lines)
