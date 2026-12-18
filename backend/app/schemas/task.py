from typing import List, Dict, Any, Optional
from datetime import datetime
from pydantic import BaseModel, Field, ConfigDict


class ToolCallStep(BaseModel):
    step_index: int = Field(..., description="0-based ordered step index")
    tool_name: str = Field(..., description="Allowlisted Android tool name")
    action: str = Field(..., description="Specific tool action or method")
    parameters: Dict[str, Any] = Field(default_factory=dict, description="Input arguments for tool")
    requires_confirmation: bool = Field(default=False, description="Whether user confirmation is required before firing")
    expected_result: Optional[str] = Field(default=None, description="Expected state condition upon success")
    timeout_seconds: int = Field(default=10, description="Max allowed execution duration")


class TaskPlan(BaseModel):
    task_id: str
    original_instruction: str
    steps: List[ToolCallStep]
    estimated_duration_seconds: float = 2.0
    requires_user_confirmation: bool = False
    confirmation_prompt: Optional[str] = None
    priority: int = 3
    scheduling_decision: str = "ENQUEUE_FIFO"
    scheduling_reason: Optional[str] = None
    depends_on_task_id: Optional[str] = None


class CheckpointReport(BaseModel):
    step_index: int
    tool_name: str
    status: str = Field(..., description="completed, failed, skipped")
    state_payload: Dict[str, Any] = Field(default_factory=dict)
    verified: bool = False
    error_message: Optional[str] = None


class CheckpointAck(BaseModel):
    task_id: str
    step_index: int
    status: str
    next_action: str = Field(..., description="continue, abort, await_confirmation")
    message: Optional[str] = None


class TaskResultSubmission(BaseModel):
    status: str = Field(..., description="completed, failed, cancelled")
    final_result: Dict[str, Any] = Field(default_factory=dict)
    execution_time_ms: int = 0
    error_details: Optional[str] = None


class TaskDetailResponse(BaseModel):
    task_id: str
    conversation_id: Optional[str] = None
    original_instruction: str
    status: str
    priority: int = 3
    scheduling_decision: str = "ENQUEUE_FIFO"
    scheduling_reason: Optional[str] = None
    depends_on_task_id: Optional[str] = None
    preempted_by_task_id: Optional[str] = None
    current_step: int
    total_steps: int
    execution_plan: List[Dict[str, Any]]
    final_result: Optional[Dict[str, Any]] = None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class QueueItem(BaseModel):
    task_id: str
    instruction: str
    priority: int
    priority_label: str  # "CRITICAL", "HIGH", "NORMAL", "LOW"
    status: str          # "queued", "executing", "paused", "waiting_dependency", "completed", "failed", "cancelled"
    scheduling_decision: str
    scheduling_reason: Optional[str] = None
    depends_on_task_id: Optional[str] = None
    preempted_by_task_id: Optional[str] = None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class QueueStatusResponse(BaseModel):
    total_active_tasks: int
    running_task: Optional[QueueItem] = None
    queued_tasks: List[QueueItem] = []
    waiting_tasks: List[QueueItem] = []
    paused_tasks: List[QueueItem] = []
    recently_finished: List[QueueItem] = []


class ReprioritizeTaskRequest(BaseModel):
    priority: int = Field(..., ge=1, le=4, description="New priority level (1: Critical to 4: Low)")
    reason: Optional[str] = Field(default=None, description="Reason for reprioritization")


class EnqueueTaskRequest(BaseModel):
    device_id: str
    original_instruction: str
    steps: List[ToolCallStep]
    priority: int = Field(default=3, ge=1, le=4)
    scheduling_decision: str = Field(default="ENQUEUE_FIFO")
    scheduling_reason: Optional[str] = None
    depends_on_task_id: Optional[str] = None
