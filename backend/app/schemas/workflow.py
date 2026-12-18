from typing import List, Dict, Any, Optional
from datetime import datetime
from pydantic import BaseModel, ConfigDict


class WorkflowSummary(BaseModel):
    id: str
    trigger_pattern: str
    description: str
    target_app: str
    success_count: int
    failure_count: int
    is_active: bool
    version: int
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)


class WorkflowEvaluationRequest(BaseModel):
    task_id: str
    is_successful: bool
    feedback_notes: Optional[str] = None


class FeedbackRequest(BaseModel):
    task_id: str
    rating: int  # 1 to 5
    comments: Optional[str] = None
    device_id: Optional[str] = None
