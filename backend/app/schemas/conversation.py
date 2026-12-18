from typing import List, Optional
from datetime import datetime
from pydantic import BaseModel, ConfigDict


class MessageCreate(BaseModel):
    sender: str
    content: str
    intent: Optional[str] = None


class MessageResponse(BaseModel):
    id: str
    conversation_id: str
    sender: str
    content: str
    intent: Optional[str] = None
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)


class ConversationSummary(BaseModel):
    id: str
    device_id: str
    title: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    message_count: int = 0
    model_config = ConfigDict(from_attributes=True)


class ConversationDetail(BaseModel):
    id: str
    device_id: str
    title: Optional[str] = None
    created_at: datetime
    messages: List[MessageResponse]
    model_config = ConfigDict(from_attributes=True)
