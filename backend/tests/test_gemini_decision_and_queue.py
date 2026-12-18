import pytest
import asyncio
from backend.app.services.gemini_provider import GeminiProvider
from backend.app.services.task_queue_service import ASISTaskQueue, task_queue_service


@pytest.mark.asyncio
async def test_gemini_provider_decision_fast_path():
    provider = GeminiProvider()
    
    # 1. Critical Stop command should yield Priority 1 or 2 and PREEMPT_CURRENT or EXECUTE_IMMEDIATELY
    resp_stop = await provider.process_user_query("gaana roko", [], [])
    assert resp_stop.priority in [1, 2]
    assert resp_stop.scheduling_decision in ["PREEMPT_CURRENT", "EXECUTE_IMMEDIATELY"]
    assert resp_stop.scheduling_reason is not None
    assert any(w in resp_stop.scheduling_reason.lower() for w in ["immediate", "pause", "stop", "priority", "critical"])

    # 2. Volume control should yield Priority 2 and EXECUTE_IMMEDIATELY
    resp_vol = await provider.process_user_query("volume 60", [], [])
    assert resp_vol.priority == 2
    assert resp_vol.scheduling_decision == "EXECUTE_IMMEDIATELY"

    # 3. Standard open app should yield Priority 3
    resp_open = await provider.process_user_query("open spotify", [], [])
    assert resp_open.priority == 3
    assert resp_open.scheduling_decision == "EXECUTE_IMMEDIATELY"

    # 4. Conversational Greetings ("Hii", "Hello") should return warm conversational greeting, NEVER robotic templates
    resp_hi = await provider.process_user_query("Hii", [], [])
    assert resp_hi.intent in ["greeting", "general_chat"]
    assert len(resp_hi.spoken_summary) > 5
    assert "You asked" not in resp_hi.spoken_summary
    assert "ASIS 1 is active and ready. You asked" not in resp_hi.spoken_summary

    # 5. Well-being question ("kaise ho")
    resp_status = await provider.process_user_query("kaise ho", [], [])
    assert resp_status.intent in ["status_check", "general_chat"]
    assert len(resp_status.spoken_summary) > 5

    # 6. Identity question ("who are you")
    resp_identity = await provider.process_user_query("who are you", [], [])
    assert resp_identity.intent in ["identity", "general_chat"]
    assert "ASIS 1" in resp_identity.spoken_summary or len(resp_identity.spoken_summary) > 5


@pytest.mark.asyncio
async def test_gemini_provider_multi_step_decision():
    provider = GeminiProvider()
    resp = await provider.process_user_query("Open YouTube and search lo-fi and play", [], [])
    assert resp.execution_type in ["task_plan", "direct_action"]
    assert resp.priority in [1, 2, 3]
    assert resp.scheduling_decision in ["ENQUEUE_PRIORITY", "EXECUTE_IMMEDIATELY", "ENQUEUE_FIFO"]
    assert resp.scheduling_reason is not None
    assert resp.planned_steps is not None
    assert len(resp.planned_steps) >= 2


@pytest.mark.asyncio
async def test_task_queue_priority_ordering():
    # Fresh isolated queue instance without background auto-pop for testing pure ordering
    queue = ASISTaskQueue(max_concurrent=1)

    # Enqueue in reverse priority order: Normal (3) -> Low (4) -> High (2) -> Critical (1)
    await queue.enqueue(task_id="t_norm", instruction="Play song", priority=3)
    await queue.enqueue(task_id="t_low", instruction="Background sync", priority=4)
    await queue.enqueue(task_id="t_high", instruction="Skip track", priority=2)
    await queue.enqueue(task_id="t_crit", instruction="Emergency brake alert", priority=1)

    status = await queue.get_queue_status()
    queued_ids = [t.task_id for t in status.queued_tasks]
    
    # Priority ordering must be: 1 (Critical), 2 (High), 3 (Normal), 4 (Low)
    assert queued_ids == ["t_crit", "t_high", "t_norm", "t_low"]


@pytest.mark.asyncio
async def test_task_queue_reprioritization():
    queue = ASISTaskQueue(max_concurrent=1)

    await queue.enqueue(task_id="t1", instruction="Task 1", priority=4)
    await queue.enqueue(task_id="t2", instruction="Task 2", priority=3)

    # Initially t2 (P3) is before t1 (P4)
    status1 = await queue.get_queue_status()
    assert [t.task_id for t in status1.queued_tasks] == ["t2", "t1"]

    # Now reprioritize t1 to P1 (Critical)
    updated = await queue.reprioritize("t1", new_priority=1, reason="User escalated urgency")
    assert updated is True

    status2 = await queue.get_queue_status()
    assert [t.task_id for t in status2.queued_tasks] == ["t1", "t2"]
    assert status2.queued_tasks[0].priority == 1
    assert status2.queued_tasks[0].priority_label == "CRITICAL"


@pytest.mark.asyncio
async def test_task_queue_dependency_resolution():
    queue = ASISTaskQueue(max_concurrent=1)

    # Task B depends on Task A
    await queue.enqueue(task_id="task_A", instruction="Calculate navigation route", priority=3)
    await queue.enqueue(
        task_id="task_B",
        instruction="Download offline map region",
        priority=2,
        scheduling_decision="WAIT_DEPENDENCY",
        depends_on_task_id="task_A"
    )

    status = await queue.get_queue_status()
    assert any(t.task_id == "task_A" for t in status.queued_tasks)
    assert any(t.task_id == "task_B" for t in status.waiting_tasks)

    # Complete Task A and trigger post-task cleanup
    await queue._post_task_cleanup("task_A")

    # Now Task B should be automatically released into the queued_tasks
    status_after = await queue.get_queue_status()
    assert len(status_after.waiting_tasks) == 0
    assert any(t.task_id == "task_B" for t in status_after.queued_tasks)


@pytest.mark.asyncio
async def test_task_queue_preemption_and_resume():
    queue = ASISTaskQueue(max_concurrent=1)

    # Simulate a long running task
    queue._running_tasks["long_running"] = {
        "task_id": "long_running",
        "instruction": "Navigating highway",
        "priority": 3,
        "scheduling_decision": "ENQUEUE_FIFO",
        "status": "executing",
        "created_at": queue._to_queue_item({"task_id": "x"}).created_at,
        "updated_at": queue._to_queue_item({"task_id": "x"}).updated_at,
    }

    # Enqueue a Priority 1 CRITICAL task with PREEMPT_CURRENT
    await queue.enqueue(
        task_id="critical_call",
        instruction="Incoming urgent call",
        priority=1,
        scheduling_decision="PREEMPT_CURRENT",
        scheduling_reason="Urgent call takes immediate precedence"
    )

    status = await queue.get_queue_status()
    # long_running must have been paused due to preemption!
    assert any(t.task_id == "long_running" for t in status.paused_tasks)
    assert status.paused_tasks[0].preempted_by_task_id == "critical_call"
    # critical_call is at top of queue
    assert status.queued_tasks[0].task_id == "critical_call"

    # Simulate critical_call finishing
    await queue._post_task_cleanup("critical_call")

    # long_running should have been auto-resumed back into active queue!
    status_resumed = await queue.get_queue_status()
    assert len(status_resumed.paused_tasks) == 0
    assert any(t.task_id == "long_running" for t in status_resumed.queued_tasks)


@pytest.mark.asyncio
async def test_queue_http_api(client):
    # 1. Inspect queue via API
    resp = await client.get("/api/v1/tasks/queue")
    assert resp.status_code == 200
    data = resp.json()
    assert "total_active_tasks" in data
    assert "queued_tasks" in data
    assert "waiting_tasks" in data
    assert "paused_tasks" in data

    # 2. Command with priority and queue status response
    cmd_resp = await client.post("/api/v1/assistant/command", json={
        "query": "volume 80",
        "device_id": "test_device_api"
    })
    assert cmd_resp.status_code == 200
    cmd_data = cmd_resp.json()
    assert cmd_data["priority"] == 2
    assert cmd_data["scheduling_decision"] == "EXECUTE_IMMEDIATELY"
    assert cmd_data["queue_status"] == "executing"
