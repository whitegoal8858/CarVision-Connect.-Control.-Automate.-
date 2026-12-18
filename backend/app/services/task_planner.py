import uuid
from typing import List, Dict, Any, Optional
from backend.app.core.logger import logger
from backend.app.schemas.task import TaskPlan, ToolCallStep
from backend.app.services.tool_registry import is_tool_allowed, get_tool_definition


class PlanValidationError(Exception):
    pass


class TaskPlanner:
    @staticmethod
    def validate_and_build_plan(
        original_instruction: str,
        raw_steps: List[Dict[str, Any]],
        task_id: Optional[str] = None,
        priority: int = 3,
        scheduling_decision: str = "ENQUEUE_FIFO",
        scheduling_reason: Optional[str] = None,
        depends_on_task_id: Optional[str] = None
    ) -> TaskPlan:
        """
        Validates AI-generated plan steps against allowlisted tool registry.
        Ensures NO arbitrary code or unapproved tools can execute.
        """
        if not raw_steps:
            raise PlanValidationError("Task plan must contain at least one step.")

        plan_id = task_id or str(uuid.uuid4())
        validated_steps: List[ToolCallStep] = []
        requires_user_confirmation = False
        confirmation_reasons: List[str] = []

        for idx, step_dict in enumerate(raw_steps):
            tool_name = step_dict.get("tool_name", "").strip().lower()
            if not is_tool_allowed(tool_name):
                logger.error(f"Security Alert: Rejected unauthorized tool '{tool_name}' in plan.")
                raise PlanValidationError(f"Tool '{tool_name}' is not in the allowlisted tool registry.")

            tool_def = get_tool_definition(tool_name)
            action = step_dict.get("action", "execute")
            parameters = step_dict.get("parameters", {})

            # Check if this tool requires explicit user confirmation (e.g. telephony, messaging, payments)
            step_requires_confirm = step_dict.get("requires_confirmation", False) or tool_def.requires_user_confirmation
            if step_requires_confirm:
                requires_user_confirmation = True
                confirmation_reasons.append(f"{tool_name} ({action})")

            timeout = step_dict.get("timeout_seconds", tool_def.timeout_seconds)
            expected_result = step_dict.get("expected_result", tool_def.verification_method)

            validated_steps.append(
                ToolCallStep(
                    step_index=idx,
                    tool_name=tool_name,
                    action=action,
                    parameters=parameters,
                    requires_confirmation=step_requires_confirm,
                    expected_result=expected_result,
                    timeout_seconds=timeout
                )
            )

        confirm_prompt = None
        if requires_user_confirmation:
            confirm_prompt = f"ASIS requires your authorization to proceed with: {', '.join(confirmation_reasons)}."

        return TaskPlan(
            task_id=plan_id,
            original_instruction=original_instruction,
            steps=validated_steps,
            estimated_duration_seconds=len(validated_steps) * 2.5,
            requires_user_confirmation=requires_user_confirmation,
            confirmation_prompt=confirm_prompt,
            priority=priority,
            scheduling_decision=scheduling_decision,
            scheduling_reason=scheduling_reason,
            depends_on_task_id=depends_on_task_id
        )
