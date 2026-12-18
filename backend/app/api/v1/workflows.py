from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from backend.app.core.database import get_db
from backend.app.models.workflow import Workflow
from backend.app.schemas.workflow import WorkflowSummary, WorkflowEvaluationRequest, FeedbackRequest
from backend.app.services.workflow_engine import WorkflowEngine

router = APIRouter(tags=["Workflows & Feedback"])


@router.get("/workflows", response_model=List[WorkflowSummary])
async def list_workflows(
    target_app: Optional[str] = Query(None),
    db: AsyncSession = Depends(get_db)
):
    stmt = select(Workflow).where(Workflow.is_active == True)
    if target_app:
        stmt = stmt.where(Workflow.target_app.ilike(f"%{target_app}%"))
    res = await db.execute(stmt)
    workflows = res.scalars().all()
    return [WorkflowSummary.model_validate(w) for w in workflows]


@router.post("/workflows/{workflow_id}/evaluate")
async def evaluate_workflow(
    workflow_id: str,
    evaluation: WorkflowEvaluationRequest,
    db: AsyncSession = Depends(get_db)
):
    await WorkflowEngine.record_execution_outcome(db, workflow_id, evaluation.is_successful)
    return {"status": "recorded", "workflow_id": workflow_id}


@router.post("/feedback")
async def submit_feedback(
    feedback: FeedbackRequest,
    db: AsyncSession = Depends(get_db)
):
    return {
        "status": "received",
        "task_id": feedback.task_id,
        "rating": feedback.rating,
        "message": "Thank you for the feedback. This helps ASIS 1 improve workflow execution."
    }
