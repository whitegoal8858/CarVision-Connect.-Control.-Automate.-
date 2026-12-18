from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from sqlalchemy.orm import selectinload
from backend.app.core.database import get_db
from backend.app.models.conversation import Conversation, Message
from backend.app.schemas.conversation import ConversationSummary, ConversationDetail, MessageResponse

router = APIRouter(prefix="/conversations", tags=["Conversations"])


@router.get("", response_model=List[ConversationSummary])
async def list_conversations(
    device_id: Optional[str] = Query(None),
    limit: int = Query(20, le=100),
    db: AsyncSession = Depends(get_db)
):
    query = select(Conversation).order_by(Conversation.updated_at.desc()).limit(limit)
    if device_id:
        query = query.where(Conversation.device_id == device_id)
    res = await db.execute(query)
    conversations = res.scalars().all()

    summaries = []
    for c in conversations:
        # Message count
        count_stmt = select(func.count(Message.id)).where(Message.conversation_id == c.id)
        count_res = await db.execute(count_stmt)
        msg_count = count_res.scalar_one()

        summaries.append(ConversationSummary(
            id=c.id,
            device_id=c.device_id,
            title=c.title or "New Conversation",
            created_at=c.created_at,
            updated_at=c.updated_at,
            message_count=msg_count
        ))
    return summaries


@router.get("/{conversation_id}", response_model=ConversationDetail)
async def get_conversation_detail(
    conversation_id: str,
    db: AsyncSession = Depends(get_db)
):
    stmt = select(Conversation).where(Conversation.id == conversation_id).options(selectinload(Conversation.messages))
    res = await db.execute(stmt)
    conv = res.scalar_one_or_none()
    if not conv:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found")

    messages_dto = [
        MessageResponse(
            id=m.id,
            conversation_id=m.conversation_id,
            sender=m.sender,
            content=m.content,
            intent=m.intent,
            created_at=m.created_at
        )
        for m in conv.messages
    ]

    return ConversationDetail(
        id=conv.id,
        device_id=conv.device_id,
        title=conv.title or "New Conversation",
        created_at=conv.created_at,
        messages=messages_dto
    )
