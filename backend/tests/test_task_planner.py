import pytest
from backend.app.services.task_planner import TaskPlanner, PlanValidationError


def test_valid_plan_generation():
    raw_steps = [
        {
            "tool_name": "app_launcher",
            "action": "open",
            "parameters": {"app_name": "spotify"},
            "requires_confirmation": False
        },
        {
            "tool_name": "media_control",
            "action": "play",
            "parameters": {},
            "requires_confirmation": False
        }
    ]

    plan = TaskPlanner.validate_and_build_plan(
        original_instruction="Open Spotify and play",
        raw_steps=raw_steps
    )

    assert plan.task_id is not None
    assert len(plan.steps) == 2
    assert plan.steps[0].tool_name == "app_launcher"
    assert plan.steps[1].tool_name == "media_control"
    assert plan.requires_user_confirmation is False


def test_security_rejection_of_unauthorized_tool():
    malicious_steps = [
        {
            "tool_name": "arbitrary_shell_exec",
            "action": "run",
            "parameters": {"command": "rm -rf /"}
        }
    ]

    with pytest.raises(PlanValidationError) as exc_info:
        TaskPlanner.validate_and_build_plan(
            original_instruction="Run bad command",
            raw_steps=malicious_steps
        )
    assert "not in the allowlisted tool registry" in str(exc_info.value)


def test_confirmation_required_for_sensitive_action():
    phone_steps = [
        {
            "tool_name": "telephony",
            "action": "call",
            "parameters": {"contact_name_or_number": "Mom"}
        }
    ]

    plan = TaskPlanner.validate_and_build_plan(
        original_instruction="Call Mom",
        raw_steps=phone_steps
    )

    assert plan.requires_user_confirmation is True
    assert "authorization" in plan.confirmation_prompt.lower()
