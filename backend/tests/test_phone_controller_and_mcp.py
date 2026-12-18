import pytest
from backend.app.services.gemini_provider import GeminiProvider
from backend.app.services.phone_mcp_service import phone_mcp_service


@pytest.mark.asyncio
async def test_telephony_fast_path_intents():
    provider = GeminiProvider()

    # 1. Answer Call -> Priority 1, PREEMPT_CURRENT
    resp_answer = await provider.process_user_query("call uthao", [], [])
    assert resp_answer.priority == 1
    assert resp_answer.scheduling_decision == "PREEMPT_CURRENT"
    assert resp_answer.direct_action_tool == "telephony_answer_call"

    # 2. Reject Call -> Priority 1, PREEMPT_CURRENT
    resp_reject = await provider.process_user_query("call kaato", [], [])
    assert resp_reject.priority == 1
    assert resp_reject.scheduling_decision == "PREEMPT_CURRENT"
    assert resp_reject.direct_action_tool == "telephony_reject_call"


@pytest.mark.asyncio
async def test_communication_fast_path_intents():
    provider = GeminiProvider()

    # WhatsApp Readout
    resp_wa = await provider.process_user_query("whatsapp message padho", [], [])
    assert resp_wa.priority == 2
    assert resp_wa.direct_action_tool == "whatsapp_read_messages"

    # SMS Readout
    resp_sms = await provider.process_user_query("read sms", [], [])
    assert resp_sms.priority == 2
    assert resp_sms.direct_action_tool == "sms_read_messages"

    # Email Readout
    resp_mail = await provider.process_user_query("unread mail padho", [], [])
    assert resp_mail.priority == 2
    assert resp_mail.direct_action_tool == "email_read_unread"


@pytest.mark.asyncio
async def test_phone_mcp_service_execution():
    # Simulate incoming call
    phone_mcp_service.simulate_incoming_call(caller_name="Papa", phone_number="+91 98765 00000")
    status = await phone_mcp_service.get_call_status()
    assert status["is_ringing"] is True
    assert status["caller"] == "Papa"

    # Answer call
    ans = await phone_mcp_service.answer_call()
    assert ans["status"] == "call_active"
    assert ans["audio_route"] == "hands_free_car_speaker"
    assert "Papa" in ans["spoken_feedback"]

    # Reject / End call
    rej = await phone_mcp_service.reject_call(send_sms_reason="Driving right now.")
    assert rej["status"] == "call_rejected"
    assert rej["auto_reply_sent"] is True

    # WhatsApp unread
    wa = await phone_mcp_service.read_whatsapp_messages(limit=2)
    assert wa["count"] >= 1
    assert "WhatsApp" in wa["spoken_feedback"]

    # SMS unread
    sms = await phone_mcp_service.read_sms_messages(limit=2)
    assert sms["count"] >= 1
    assert "SMS" in sms["spoken_feedback"]

    # Email unread
    mail = await phone_mcp_service.read_unread_emails(limit=2)
    assert mail["count"] >= 1
    assert "email" in mail["spoken_feedback"].lower()


@pytest.mark.asyncio
async def test_assistant_command_telephony_flow(client):
    # Simulate call first
    phone_mcp_service.simulate_incoming_call("Mama Ji", "+91 99999 11111")

    # Command: "call uthao"
    resp = await client.post("/api/v1/assistant/command", json={
        "query": "call uthao",
        "device_id": "test_car_phone"
    })
    assert resp.status_code == 200
    data = resp.json()
    assert data["priority"] == 1
    assert data["scheduling_decision"] == "PREEMPT_CURRENT"
    assert data["direct_action"]["tool_name"] == "telephony_answer_call"
    assert "Mama Ji" in data["response_text"]


@pytest.mark.asyncio
async def test_system_communication_endpoints(client):
    # Services status should include phone, whatsapp, sms, email MCP
    s_resp = await client.get("/api/v1/system/services")
    assert s_resp.status_code == 200
    svc_ids = [s["id"] for s in s_resp.json()["services"]]
    assert "telephony_mcp" in svc_ids
    assert "whatsapp_mcp" in svc_ids
    assert "sms_mcp" in svc_ids
    assert "email_mcp" in svc_ids

    # Query whatsapp, sms, email endpoints
    wa_resp = await client.get("/api/v1/system/whatsapp/messages")
    assert wa_resp.status_code == 200
    assert "messages" in wa_resp.json()

    sms_resp = await client.get("/api/v1/system/sms/messages")
    assert sms_resp.status_code == 200
    assert "messages" in sms_resp.json()

    mail_resp = await client.get("/api/v1/system/email/messages")
    assert mail_resp.status_code == 200
    assert "emails" in mail_resp.json()
