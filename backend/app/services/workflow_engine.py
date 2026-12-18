from typing import List, Optional, Dict, Any
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update
from backend.app.models.workflow import Workflow
from backend.app.core.logger import logger


class WorkflowEngine:
    @staticmethod
    async def find_matching_workflow(
        session: AsyncSession,
        query: str
    ) -> Optional[Workflow]:
        """Finds an existing validated workflow matching the trigger pattern."""
        q_clean = query.strip().lower()
        stmt = select(Workflow).where(Workflow.is_active == True)
        result = await session.execute(stmt)
        workflows = result.scalars().all()

        for wf in workflows:
            if wf.trigger_pattern.lower() in q_clean or q_clean in wf.trigger_pattern.lower():
                logger.info(f"Matched reusable workflow '{wf.id}' for query '{query}'")
                return wf
        return None

    @staticmethod
    async def record_execution_outcome(
        session: AsyncSession,
        workflow_id: str,
        success: bool
    ) -> None:
        """Updates success/failure metrics and auto-invalidates failing workflows."""
        stmt = select(Workflow).where(Workflow.id == workflow_id)
        result = await session.execute(stmt)
        wf = result.scalar_one_or_none()

        if not wf:
            return

        if success:
            wf.success_count += 1
        else:
            wf.failure_count += 1
            # If failures exceed 3 and failure rate is > 50%, mark inactive
            if wf.failure_count >= 3 and wf.failure_count > wf.success_count:
                wf.is_active = False
                logger.warning(f"Workflow '{workflow_id}' auto-invalidated due to repeated failures.")

        await session.commit()
