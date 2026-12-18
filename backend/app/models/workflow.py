import uuid
from datetime import datetime, timezone
from sqlalchemy import Column, String, Text, Integer, Boolean, DateTime, JSON
from backend.app.core.database import Base


def utc_now():
    return datetime.now(timezone.utc)


class Workflow(Base):
    __tablename__ = "workflows"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    trigger_pattern = Column(String(255), nullable=False, index=True)
    description = Column(Text, nullable=False)
    target_app = Column(String(128), nullable=False, index=True)
    steps_template = Column(JSON, nullable=False)
    success_count = Column(Integer, default=0)
    failure_count = Column(Integer, default=0)
    is_active = Column(Boolean, default=True)
    version = Column(Integer, default=1)
    created_at = Column(DateTime, default=utc_now)
    updated_at = Column(DateTime, default=utc_now, onupdate=utc_now)
