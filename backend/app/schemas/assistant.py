from typing import Optional, Dict, Any, List
from pydantic import BaseModel, Field
from backend.app.schemas.task import TaskPlan


class CommandRequest(BaseModel):
    query: str = Field(..., min_length=1, description="Natural language voice or text instruction")
    device_id: str = Field(..., description="Unique client device identifier")
    conversation_id: Optional[str] = Field(default=None, description="Active conversation identifier")
    language: str = Field(default="en", description="Language code e.g. en, hi, hinglish")
    client_capabilities: Dict[str, Any] = Field(
        default_factory=dict,
        description="Supported Android tools, accessibility permissions, etc."
    )


class DirectExecutionPayload(BaseModel):
    tool_name: str
    action: str
    parameters: Dict[str, Any] = Field(default_factory=dict)
    spoken_feedback: str


class CommandResponse(BaseModel):
    query: str
    conversation_id: str
    execution_mode: str = Field(..., description="'direct_answer', 'direct_action', or 'planned_task'")
    response_text: str = Field(..., description="Spoken or textual response to present to user")
    priority: int = Field(default=3, description="1: Critical, 2: High, 3: Normal, 4: Low")
    scheduling_decision: str = Field(default="EXECUTE_IMMEDIATELY", description="LLM scheduling decision")
    scheduling_reason: Optional[str] = Field(default=None, description="LLM rationale for execution order and priority")
    queue_status: Optional[str] = Field(default=None, description="executing, queued, paused, waiting_dependency")
    queue_position: Optional[int] = Field(default=None, description="Index in queue if task was queued")
    direct_action: Optional[DirectExecutionPayload] = None
    task_plan: Optional[TaskPlan] = None
    suggested_followups: List[str] = Field(default_factory=list)
