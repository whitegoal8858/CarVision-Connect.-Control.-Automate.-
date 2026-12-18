from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from backend.app.core.database import get_db
from backend.app.core.logger import logger
from backend.app.models.task import Task, TaskCheckpoint
from backend.app.schemas.task import (
    TaskDetailResponse,
    CheckpointReport,
    CheckpointAck,
    TaskResultSubmission,
    QueueStatusResponse,
    ReprioritizeTaskRequest,
    EnqueueTaskRequest
)
from backend.app.services.task_queue_service import task_queue_service
from backend.app.services.task_planner import TaskPlanner, PlanValidationError

router = APIRouter(prefix="/tasks", tags=["Tasks"])


@router.get("/queue", response_model=QueueStatusResponse)
async def get_task_queue():
    """
    Returns the live status of the ASIS 1 Autonomous Task Queue:
    running task, queued tasks ordered by priority, waiting dependency tasks, and paused tasks.
    """
    return await task_queue_service.get_queue_status()


@router.post("/queue/{task_id}/reprioritize")
async def reprioritize_task(task_id: str, request: ReprioritizeTaskRequest):
    """
    Allows Gemini or user to dynamically reprioritize a queued or waiting task.
    """
    success = await task_queue_service.reprioritize(
        task_id=task_id,
        new_priority=request.priority,
        reason=request.reason
    )
    if not success:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Task {task_id} not found in active queue or waiting pool"
        )
    return {"status": "success", "task_id": task_id, "new_priority": request.priority}


@router.post("/queue/{task_id}/pause")
async def pause_task(task_id: str):
    """Pauses a running or queued task."""
    success = await task_queue_service.pause_task(task_id)
    if not success:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Task {task_id} not found in running or queued state"
        )
    return {"status": "paused", "task_id": task_id}


@router.post("/queue/{task_id}/resume")
async def resume_task(task_id: str):
    """Resumes a paused task and places it back into the active priority queue."""
    success = await task_queue_service.resume_task(task_id)
    if not success:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Task {task_id} not found in paused state"
        )
    return {"status": "resumed", "task_id": task_id}


@router.post("/enqueue")
async def enqueue_custom_task(request: EnqueueTaskRequest, db: AsyncSession = Depends(get_db)):
    """Directly enqueues a validated multi-step task with assigned priority and scheduling metadata."""
    try:
        validated_plan = TaskPlanner.validate_and_build_plan(
            original_instruction=request.original_instruction,
            raw_steps=[s.model_dump() for s in request.steps],
            priority=request.priority,
            scheduling_decision=request.scheduling_decision,
            scheduling_reason=request.scheduling_reason,
            depends_on_task_id=request.depends_on_task_id
        )
    except PlanValidationError as pve:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(pve))

    task = Task(
        id=validated_plan.task_id,
        device_id=request.device_id,
        original_instruction=request.original_instruction,
        status="queued",
        priority=validated_plan.priority,
        scheduling_decision=validated_plan.scheduling_decision,
        scheduling_reason=validated_plan.scheduling_reason,
        depends_on_task_id=validated_plan.depends_on_task_id,
        total_steps=len(validated_plan.steps),
        execution_plan=[s.model_dump() for s in validated_plan.steps]
    )
    db.add(task)
    await db.commit()

    enqueue_entry = await task_queue_service.enqueue(
        task_id=validated_plan.task_id,
        instruction=request.original_instruction,
        priority=validated_plan.priority,
        scheduling_decision=validated_plan.scheduling_decision,
        scheduling_reason=validated_plan.scheduling_reason,
        depends_on_task_id=validated_plan.depends_on_task_id,
        steps=[s.model_dump() for s in validated_plan.steps]
    )
    return {"status": "queued", "task_plan": validated_plan, "queue_entry": enqueue_entry}


@router.get("/{task_id}", response_model=TaskDetailResponse)
async def get_task_details(task_id: str, db: AsyncSession = Depends(get_db)):
    stmt = select(Task).where(Task.id == task_id)
    res = await db.execute(stmt)
    task = res.scalar_one_or_none()
    if not task:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found")

    return TaskDetailResponse(
        task_id=task.id,
        conversation_id=task.conversation_id,
        original_instruction=task.original_instruction,
        status=task.status,
        priority=task.priority or 3,
        scheduling_decision=task.scheduling_decision or "ENQUEUE_FIFO",
        scheduling_reason=task.scheduling_reason,
        depends_on_task_id=task.depends_on_task_id,
        preempted_by_task_id=task.preempted_by_task_id,
        current_step=task.current_step,
        total_steps=task.total_steps,
        execution_plan=task.execution_plan or [],
        final_result=task.final_result,
        created_at=task.created_at,
        updated_at=task.updated_at
    )


@router.post("/{task_id}/checkpoint", response_model=CheckpointAck)
async def record_task_checkpoint(
    task_id: str,
    report: CheckpointReport,
    db: AsyncSession = Depends(get_db)
):
    stmt = select(Task).where(Task.id == task_id)
    res = await db.execute(stmt)
    task = res.scalar_one_or_none()
    if not task:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found")

    checkpoint = TaskCheckpoint(
        task_id=task.id,
        step_index=report.step_index,
        tool_name=report.tool_name,
        state_payload=report.state_payload,
        verified=report.verified,
        error_message=report.error_message
    )
    db.add(checkpoint)

    # Update task progress
    task.current_step = report.step_index + 1
    if report.status == "failed":
        task.status = "failed"
        next_action = "abort"
    elif task.current_step >= task.total_steps:
        task.status = "verifying"
        next_action = "complete"
    else:
        task.status = "executing"
        next_action = "continue"

    await db.commit()
    logger.info(f"Task {task_id} checkpoint recorded: step={report.step_index}, status={report.status}")

    return CheckpointAck(
        task_id=task.id,
        step_index=report.step_index,
        status=report.status,
        next_action=next_action,
        message="Checkpoint recorded successfully"
    )


@router.post("/{task_id}/result")
async def record_task_result(
    task_id: str,
    result_data: TaskResultSubmission,
    db: AsyncSession = Depends(get_db)
):
    stmt = select(Task).where(Task.id == task_id)
    res = await db.execute(stmt)
    task = res.scalar_one_or_none()
    if not task:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found")

    task.status = result_data.status
    task.final_result = {
        "result": result_data.final_result,
        "execution_time_ms": result_data.execution_time_ms,
        "error_details": result_data.error_details
    }
    await db.commit()

    return {"status": "success", "task_id": task_id, "final_status": task.status}


@router.post("/{task_id}/cancel")
async def cancel_task(task_id: str, db: AsyncSession = Depends(get_db)):
    stmt = select(Task).where(Task.id == task_id)
    res = await db.execute(stmt)
    task = res.scalar_one_or_none()
    if not task:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found")

    task.status = "cancelled"
    await db.commit()
    await task_queue_service.cancel_task(task_id)
    return {"status": "cancelled", "task_id": task_id}
