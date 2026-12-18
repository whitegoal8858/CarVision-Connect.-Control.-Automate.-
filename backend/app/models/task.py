import uuid
from datetime import datetime, timezone
from sqlalchemy import Column, String, Text, Integer, Boolean, DateTime, ForeignKey, JSON
from sqlalchemy.orm import relationship
from backend.app.core.database import Base


def utc_now():
    return datetime.now(timezone.utc)


class Task(Base):
    __tablename__ = "tasks"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    conversation_id = Column(String(36), ForeignKey("conversations.id", ondelete="SET NULL"), nullable=True)
    device_id = Column(String(64), nullable=False, index=True)
    original_instruction = Column(Text, nullable=False)
    status = Column(String(32), nullable=False, default="created", index=True) 
    # created, planned, awaiting_confirmation, queued, executing, paused, waiting_dependency, verifying, completed, failed, cancelled
    priority = Column(Integer, default=3, index=True)  # 1: Critical, 2: High, 3: Normal, 4: Low
    scheduling_decision = Column(String(32), default="ENQUEUE_FIFO")  # EXECUTE_IMMEDIATELY, PREEMPT_CURRENT, ENQUEUE_PRIORITY, ENQUEUE_FIFO, WAIT_DEPENDENCY
    scheduling_reason = Column(Text, nullable=True)
    depends_on_task_id = Column(String(36), nullable=True)
    preempted_by_task_id = Column(String(36), nullable=True)
    current_step = Column(Integer, default=0)
    total_steps = Column(Integer, default=0)
    execution_plan = Column(JSON, nullable=False)  # List of ordered steps
    final_result = Column(JSON, nullable=True)
    created_at = Column(DateTime, default=utc_now)
    updated_at = Column(DateTime, default=utc_now, onupdate=utc_now)

    conversation = relationship("Conversation", back_populates="tasks")
    checkpoints = relationship("TaskCheckpoint", back_populates="task", cascade="all, delete-orphan", order_by="TaskCheckpoint.step_index")


class TaskCheckpoint(Base):
    __tablename__ = "task_checkpoints"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    task_id = Column(String(36), ForeignKey("tasks.id", ondelete="CASCADE"), nullable=False, index=True)
    step_index = Column(Integer, nullable=False)
    tool_name = Column(String(64), nullable=False)
    state_payload = Column(JSON, nullable=False)
    verified = Column(Boolean, default=False)
    error_message = Column(Text, nullable=True)
    created_at = Column(DateTime, default=utc_now)

    task = relationship("Task", back_populates="checkpoints")
