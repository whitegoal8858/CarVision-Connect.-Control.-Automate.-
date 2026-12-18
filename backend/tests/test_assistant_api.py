import pytest

@pytest.mark.asyncio
async def test_assistant_command_direct_action(client):
    payload = {
        "query": "Open Spotify",
        "device_id": "test_device_123",
        "language": "en"
    }

    response = await client.post("/api/v1/assistant/command", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert data["execution_mode"] == "direct_action"
    assert data["direct_action"]["tool_name"] == "app_launcher"
    assert data["direct_action"]["parameters"]["app_name"] == "spotify"
    assert "spotify" in data["response_text"].lower()


@pytest.mark.asyncio
async def test_assistant_command_task_plan(client):
    payload = {
        "query": "Open YouTube and search lo-fi",
        "device_id": "test_device_123",
        "language": "en"
    }

    response = await client.post("/api/v1/assistant/command", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert data["execution_mode"] == "planned_task"
    assert data["task_plan"] is not None
    assert len(data["task_plan"]["steps"]) >= 2
    assert data["task_plan"]["steps"][0]["tool_name"] in ["app_launcher", "desktop_launch", "desktop_web_search"]


@pytest.mark.asyncio
async def test_checkpoint_and_task_result_flow(client):
    # First create a task
    cmd_resp = await client.post("/api/v1/assistant/command", json={
        "query": "Open YouTube and click search",
        "device_id": "test_device_123"
    })
    data = cmd_resp.json()
    task_id = data["task_plan"]["task_id"]

    # Submit step 0 checkpoint
    cp_resp = await client.post(f"/api/v1/tasks/{task_id}/checkpoint", json={
        "step_index": 0,
        "tool_name": "app_launcher",
        "status": "completed",
        "state_payload": {"package": "com.google.android.youtube"},
        "verified": True
    })
    assert cp_resp.status_code == 200
    assert cp_resp.json()["status"] == "completed"

    # Submit final task result
    res_resp = await client.post(f"/api/v1/tasks/{task_id}/result", json={
        "status": "completed",
        "final_result": {"status": "all_steps_verified"},
        "execution_time_ms": 1250
    })
    assert res_resp.status_code == 200
    assert res_resp.json()["final_status"] == "completed"
