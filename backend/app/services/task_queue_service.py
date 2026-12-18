import asyncio
from datetime import datetime, timezone
from typing import Dict, List, Optional, Any
from sqlalchemy import select, update
from backend.app.core.database import AsyncSessionLocal
from backend.app.core.logger import logger
from backend.app.models.task import Task
from backend.app.schemas.task import QueueItem, QueueStatusResponse


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


PRIORITY_LABELS = {
    1: "CRITICAL",
    2: "HIGH",
    3: "NORMAL",
    4: "LOW"
}


class ASISTaskQueue:
    """
    Inbuilt Autonomous Task Queue for ASIS 1.
    Directs task execution order using Gemini LLM priority & dependency decisions:
    - Priority-based scheduling (CRITICAL=1, HIGH=2, NORMAL=3, LOW=4)
    - Preemption (Pauses running task when critical urgent command arrives, auto-resumes after)
    - Dependency resolution (Holds tasks until prerequisite tasks finish)
    - Concurrency control and persistent state tracking
    """

    def __init__(self, max_concurrent: int = 1):
        self.max_concurrent = max_concurrent
        self._lock = asyncio.Lock()
        self._queue: List[Dict[str, Any]] = []  # Ordered ready queue
        self._running_tasks: Dict[str, Dict[str, Any]] = {}
        self._waiting_dependencies: Dict[str, List[Dict[str, Any]]] = {}  # dep_task_id -> [tasks]
        self._paused_tasks: Dict[str, Dict[str, Any]] = {}
        self._recently_finished: List[Dict[str, Any]] = []
        self._worker_task: Optional[asyncio.Task] = None
        self._running = False
        self._event = asyncio.Event()

    async def start(self):
        """Starts the background queue worker."""
        if not self._running:
            self._running = True
            self._worker_task = asyncio.create_task(self._worker_loop())
            logger.info("ASIS 1 Autonomous Task Queue worker started.")

    async def stop(self):
        """Stops the background queue worker."""
        self._running = False
        self._event.set()
        if self._worker_task:
            self._worker_task.cancel()
            try:
                await self._worker_task
            except asyncio.CancelledError:
                pass
            self._worker_task = None
        logger.info("ASIS 1 Autonomous Task Queue worker stopped.")

    async def enqueue(
        self,
        task_id: str,
        instruction: str,
        priority: int = 3,
        scheduling_decision: str = "ENQUEUE_FIFO",
        scheduling_reason: Optional[str] = None,
        depends_on_task_id: Optional[str] = None,
        steps: Optional[List[Dict[str, Any]]] = None
    ) -> Dict[str, Any]:
        """
        Enqueues a task into the ASIS 1 Queue based on Gemini's autonomous decision.
        """
        async with self._lock:
            now = utc_now()
            task_entry = {
                "task_id": task_id,
                "instruction": instruction,
                "priority": max(1, min(4, priority)),
                "scheduling_decision": scheduling_decision,
                "scheduling_reason": scheduling_reason,
                "depends_on_task_id": depends_on_task_id,
                "preempted_by_task_id": None,
                "steps": steps or [],
                "created_at": now,
                "updated_at": now,
                "status": "queued"
            }

            # 1. Dependency Check
            if depends_on_task_id:
                # Check if dependency is already completed
                dep_completed = await self._is_task_completed(depends_on_task_id)
                if not dep_completed:
                    task_entry["status"] = "waiting_dependency"
                    if depends_on_task_id not in self._waiting_dependencies:
                        self._waiting_dependencies[depends_on_task_id] = []
                    self._waiting_dependencies[depends_on_task_id].append(task_entry)
                    await self._update_db_task_status(task_id, "waiting_dependency")
                    logger.info(
                        f"Task {task_id} waiting on dependency {depends_on_task_id}. "
                        f"Reason: {scheduling_reason}"
                    )
                    return task_entry

            # 2. Preemption Check (Critical task arrives)
            if (priority == 1 or scheduling_decision == "PREEMPT_CURRENT") and self._running_tasks:
                # Preempt currently running task
                for running_id, running_entry in list(self._running_tasks.items()):
                    logger.warning(
                        f"PREEMPTION: Task {task_id} (CRITICAL) is preempting active task {running_id}!"
                    )
                    running_entry["status"] = "paused"
                    running_entry["preempted_by_task_id"] = task_id
                    running_entry["updated_at"] = utc_now()
                    self._paused_tasks[running_id] = running_entry
                    del self._running_tasks[running_id]
                    await self._update_db_task_status(
                        running_id,
                        status="paused",
                        preempted_by_task_id=task_id
                    )

            # 3. Insert into Ready Queue according to Priority and Decision
            if scheduling_decision == "EXECUTE_IMMEDIATELY" or priority == 1:
                # Insert at highest position
                self._queue.insert(0, task_entry)
            else:
                # Insert sorted by (priority ascending, created_at ascending)
                self._queue.append(task_entry)
                self._queue.sort(key=lambda t: (t["priority"], t["created_at"]))

            await self._update_db_task_status(task_id, "queued")
            queue_pos = self._queue.index(task_entry) + 1
            task_entry["queue_position"] = queue_pos

            logger.info(
                f"Enqueued task {task_id} [P{priority}:{PRIORITY_LABELS[priority]}]. "
                f"Queue pos: {queue_pos}. Decision: {scheduling_decision}. Reason: {scheduling_reason}"
            )

            # Wake up worker
            self._event.set()
            return task_entry

    async def reprioritize(self, task_id: str, new_priority: int, reason: Optional[str] = None) -> bool:
        """
        Dynamically shifts task priority within the queue.
        """
        async with self._lock:
            new_p = max(1, min(4, new_priority))
            # Find in queue
            target = next((t for t in self._queue if t["task_id"] == task_id), None)
            if target:
                target["priority"] = new_p
                target["scheduling_reason"] = reason or f"Reprioritized to {PRIORITY_LABELS[new_p]}"
                target["updated_at"] = utc_now()
                self._queue.sort(key=lambda t: (t["priority"], t["created_at"]))
                await self._update_db_task_priority(task_id, new_p, target["scheduling_reason"])
                logger.info(f"Task {task_id} reprioritized to {new_p} ({PRIORITY_LABELS[new_p]})")
                return True

            # If it's waiting on dependency, update priority for when it gets unlocked
            for dep_id, tasks in self._waiting_dependencies.items():
                for t in tasks:
                    if t["task_id"] == task_id:
                        t["priority"] = new_p
                        t["scheduling_reason"] = reason or f"Reprioritized to {PRIORITY_LABELS[new_p]}"
                        t["updated_at"] = utc_now()
                        await self._update_db_task_priority(task_id, new_p, t["scheduling_reason"])
                        return True
            return False

    async def pause_task(self, task_id: str) -> bool:
        """Pauses a running or queued task."""
        async with self._lock:
            # Check running
            if task_id in self._running_tasks:
                entry = self._running_tasks.pop(task_id)
                entry["status"] = "paused"
                entry["updated_at"] = utc_now()
                self._paused_tasks[task_id] = entry
                await self._update_db_task_status(task_id, "paused")
                logger.info(f"Task {task_id} paused during execution.")
                return True

            # Check queued
            for i, entry in enumerate(self._queue):
                if entry["task_id"] == task_id:
                    self._queue.pop(i)
                    entry["status"] = "paused"
                    entry["updated_at"] = utc_now()
                    self._paused_tasks[task_id] = entry
                    await self._update_db_task_status(task_id, "paused")
                    logger.info(f"Task {task_id} paused from queue.")
                    return True
            return False

    async def resume_task(self, task_id: str) -> bool:
        """Resumes a paused task."""
        async with self._lock:
            if task_id in self._paused_tasks:
                entry = self._paused_tasks.pop(task_id)
                entry["status"] = "queued"
                entry["preempted_by_task_id"] = None
                entry["updated_at"] = utc_now()
                # Re-insert into queue according to priority
                self._queue.append(entry)
                self._queue.sort(key=lambda t: (t["priority"], t["created_at"]))
                await self._update_db_task_status(task_id, "queued")
                logger.info(f"Task {task_id} resumed back into active queue.")
                self._event.set()
                return True
            return False

    async def cancel_task(self, task_id: str) -> bool:
        """Cancels a task anywhere in the queue."""
        async with self._lock:
            if task_id in self._running_tasks:
                entry = self._running_tasks.pop(task_id)
                entry["status"] = "cancelled"
                self._recently_finished.insert(0, entry)
                await self._update_db_task_status(task_id, "cancelled")
                return True

            for i, entry in enumerate(self._queue):
                if entry["task_id"] == task_id:
                    self._queue.pop(i)
                    entry["status"] = "cancelled"
                    self._recently_finished.insert(0, entry)
                    await self._update_db_task_status(task_id, "cancelled")
                    return True

            if task_id in self._paused_tasks:
                entry = self._paused_tasks.pop(task_id)
                entry["status"] = "cancelled"
                self._recently_finished.insert(0, entry)
                await self._update_db_task_status(task_id, "cancelled")
                return True

            for dep_id, tasks in list(self._waiting_dependencies.items()):
                for i, t in enumerate(tasks):
                    if t["task_id"] == task_id:
                        tasks.pop(i)
                        t["status"] = "cancelled"
                        self._recently_finished.insert(0, t)
                        await self._update_db_task_status(task_id, "cancelled")
                        return True
            return False

    async def get_queue_status(self) -> QueueStatusResponse:
        """Returns the real-time queue snapshot."""
        async with self._lock:
            running_item = None
            if self._running_tasks:
                first_running = next(iter(self._running_tasks.values()))
                running_item = self._to_queue_item(first_running)

            queued = [self._to_queue_item(t) for t in self._queue]
            waiting = []
            for tasks in self._waiting_dependencies.values():
                for t in tasks:
                    waiting.append(self._to_queue_item(t))
            paused = [self._to_queue_item(t) for t in self._paused_tasks.values()]
            recent = [self._to_queue_item(t) for t in self._recently_finished[:10]]

            total_active = len(self._running_tasks) + len(self._queue) + len(waiting) + len(paused)

            return QueueStatusResponse(
                total_active_tasks=total_active,
                running_task=running_item,
                queued_tasks=queued,
                waiting_tasks=waiting,
                paused_tasks=paused,
                recently_finished=recent
            )

    def _to_queue_item(self, d: Dict[str, Any]) -> QueueItem:
        p = d.get("priority", 3)
        return QueueItem(
            task_id=d["task_id"],
            instruction=d.get("instruction", ""),
            priority=p,
            priority_label=PRIORITY_LABELS.get(p, "NORMAL"),
            status=d.get("status", "queued"),
            scheduling_decision=d.get("scheduling_decision", "ENQUEUE_FIFO"),
            scheduling_reason=d.get("scheduling_reason"),
            depends_on_task_id=d.get("depends_on_task_id"),
            preempted_by_task_id=d.get("preempted_by_task_id"),
            created_at=d.get("created_at", utc_now()),
            updated_at=d.get("updated_at", utc_now())
        )

    async def _worker_loop(self):
        """Internal asynchronous dispatcher that pops and handles tasks."""
        while self._running:
            try:
                task_to_execute = None
                async with self._lock:
                    if len(self._running_tasks) < self.max_concurrent and self._queue:
                        task_to_execute = self._queue.pop(0)
                        task_to_execute["status"] = "executing"
                        task_to_execute["updated_at"] = utc_now()
                        self._running_tasks[task_to_execute["task_id"]] = task_to_execute

                if task_to_execute:
                    tid = task_to_execute["task_id"]
                    await self._update_db_task_status(tid, "executing")
                    logger.info(
                        f"Executing task {tid} [P{task_to_execute['priority']}]: "
                        f"{task_to_execute['instruction']}"
                    )

                    # Execute task asynchronously
                    success = await self._execute_task(task_to_execute)

                    async with self._lock:
                        if tid in self._running_tasks:
                            del self._running_tasks[tid]

                        status_str = "completed" if success else "failed"
                        task_to_execute["status"] = status_str
                        task_to_execute["updated_at"] = utc_now()
                        self._recently_finished.insert(0, task_to_execute)
                        if len(self._recently_finished) > 20:
                            self._recently_finished.pop()

                    await self._update_db_task_status(tid, status_str)
                    logger.info(f"Task {tid} marked {status_str}.")

                    # Handle dependencies and auto-resume preempted tasks
                    await self._post_task_cleanup(tid)
                else:
                    self._event.clear()
                    try:
                        await asyncio.wait_for(self._event.wait(), timeout=1.0)
                    except asyncio.TimeoutError:
                        pass
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Error in ASISTaskQueue worker loop: {e}", exc_info=True)
                await asyncio.sleep(0.5)

    async def _execute_task(self, task_entry: Dict[str, Any]) -> bool:
        """
        Executes or simulates the tool step chain.
        """
        steps = task_entry.get("steps", [])
        if not steps:
            # Direct or non-stepped action
            await asyncio.sleep(0.05)
            return True

        for step in steps:
            # Check if task was paused while executing (e.g. by critical preemption)
            if task_entry.get("status") == "paused":
                logger.info(f"Task {task_entry['task_id']} was paused, pausing execution loop.")
                return False

            # Simulate execution step
            await asyncio.sleep(0.1)

        return True

    async def _post_task_cleanup(self, completed_task_id: str):
        """Releases dependent tasks and resumes any preempted tasks."""
        async with self._lock:
            # 1. Release any tasks waiting on this completed task
            if completed_task_id in self._waiting_dependencies:
                freed_tasks = self._waiting_dependencies.pop(completed_task_id)
                for t in freed_tasks:
                    t["status"] = "queued"
                    t["updated_at"] = utc_now()
                    self._queue.append(t)
                    await self._update_db_task_status(t["task_id"], "queued")
                    logger.info(
                        f"Dependency met! Task {t['task_id']} released into ready queue."
                    )
                self._queue.sort(key=lambda t: (t["priority"], t["created_at"]))

            # 2. Check if any paused task was preempted by this task, and auto-resume
            for p_id, p_entry in list(self._paused_tasks.items()):
                if p_entry.get("preempted_by_task_id") == completed_task_id:
                    logger.info(
                        f"Preempting task {completed_task_id} completed. Auto-resuming paused task {p_id}!"
                    )
                    del self._paused_tasks[p_id]
                    p_entry["status"] = "queued"
                    p_entry["preempted_by_task_id"] = None
                    p_entry["updated_at"] = utc_now()
                    self._queue.insert(0, p_entry)  # High resume priority
                    await self._update_db_task_status(
                        p_id,
                        status="queued",
                        preempted_by_task_id=None
                    )

            self._event.set()

    async def _is_task_completed(self, task_id: str) -> bool:
        """Checks if a task is marked completed in DB or recent cache."""
        for r in self._recently_finished:
            if r["task_id"] == task_id and r.get("status") == "completed":
                return True
        try:
            async with AsyncSessionLocal() as session:
                stmt = select(Task.status).where(Task.id == task_id)
                res = await session.execute(stmt)
                status_val = res.scalar_one_or_none()
                return status_val == "completed"
        except Exception:
            return False

    async def _update_db_task_status(
        self,
        task_id: str,
        status: str,
        preempted_by_task_id: Optional[str] = None
    ):
        try:
            async with AsyncSessionLocal() as session:
                values = {"status": status, "updated_at": utc_now()}
                if preempted_by_task_id is not None:
                    values["preempted_by_task_id"] = preempted_by_task_id
                stmt = update(Task).where(Task.id == task_id).values(**values)
                await session.execute(stmt)
                await session.commit()
        except Exception as e:
            logger.error(f"Failed to update task {task_id} status in DB: {e}")

    async def _update_db_task_priority(self, task_id: str, priority: int, reason: Optional[str]):
        try:
            async with AsyncSessionLocal() as session:
                values = {
                    "priority": priority,
                    "scheduling_reason": reason,
                    "updated_at": utc_now()
                }
                stmt = update(Task).where(Task.id == task_id).values(**values)
                await session.execute(stmt)
                await session.commit()
        except Exception as e:
            logger.error(f"Failed to update task {task_id} priority in DB: {e}")


# Global singleton instance for ASIS 1
task_queue_service = ASISTaskQueue(max_concurrent=1)
