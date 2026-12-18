import pytest


@pytest.mark.asyncio
async def test_get_services_status(client):
    resp = await client.get("/api/v1/system/services")
    assert resp.status_code == 200
    data = resp.json()
    assert "services" in data
    service_ids = [s["id"] for s in data["services"]]
    assert "gemini_llm" in service_ids
    assert "spotify_mcp" in service_ids
    assert "task_queue" in service_ids
    assert "indic_tts" in service_ids
    assert "database" in service_ids
    assert "bluetooth_link" in service_ids


@pytest.mark.asyncio
async def test_get_and_update_system_config(client):
    # 1. Get initial config
    get_resp = await client.get("/api/v1/system/config")
    assert get_resp.status_code == 200
    assert "app_name" in get_resp.json()

    # 2. Update config
    update_resp = await client.post("/api/v1/system/config", json={
        "gemini_model": "gemini-2.5-flash",
        "spotify_client_id": "test_spotify_client_id_12345",
        "spotify_client_secret": "test_spotify_secret_67890",
        "spotify_mcp_server_url": "http://localhost:3000"
    })
    assert update_resp.status_code == 200
    assert update_resp.json()["status"] == "success"

    # 3. Check updated config masked
    check_resp = await client.get("/api/v1/system/config")
    data = check_resp.json()
    assert data["gemini_model"] == "gemini-2.5-flash"
    assert "test..." in data["spotify_client_id_masked"] or "Configured" in data["spotify_client_id_masked"]


@pytest.mark.asyncio
async def test_spotify_mcp_test_connection_endpoint(client):
    resp = await client.post("/api/v1/system/spotify/connect")
    assert resp.status_code == 200
    data = resp.json()
    assert "connected" in data
    assert "message" in data


@pytest.mark.asyncio
async def test_context_analytics_phone_and_car_modes(client):
    # 1. Default / Phone Mode
    await client.post("/api/v1/system/bluetooth/toggle-car-link", json={"connected": False})
    resp_phone = await client.get("/api/v1/system/analytics")
    assert resp_phone.status_code == 200
    data_phone = resp_phone.json()
    assert data_phone["mode"] == "phone"
    assert data_phone["car_connected"] is False
    assert "phone_info" in data_phone
    assert "adb_report" in data_phone
    assert data_phone["adb_report"]["adb_status"] == "ONLINE & AUTHORIZED"

    # 2. Toggle Car Bluetooth Connection ON
    toggle_resp = await client.post("/api/v1/system/bluetooth/toggle-car-link", json={
        "connected": True,
        "device_name": "Audi MMI Navigation Plus"
    })
    assert toggle_resp.status_code == 200
    assert toggle_resp.json()["car_connected"] is True

    # 3. Car Mode Analytics
    resp_car = await client.get("/api/v1/system/analytics")
    assert resp_car.status_code == 200
    data_car = resp_car.json()
    assert data_car["mode"] == "car"
    assert data_car["car_connected"] is True
    assert "car_info" in data_car
    assert data_car["bluetooth_device"] == "Audi MMI Navigation Plus"
    assert "battery_voltage" in data_car["car_info"]
