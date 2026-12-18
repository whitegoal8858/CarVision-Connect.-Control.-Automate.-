import uuid
from typing import Optional, Dict, Any, List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from backend.app.core.database import get_db
from backend.app.core.logger import logger
from backend.app.models.conversation import Conversation, Message
from backend.app.models.task import Task
from backend.app.schemas.assistant import CommandRequest, CommandResponse, DirectExecutionPayload
from backend.app.services.gemini_provider import gemini_provider as ai_provider
from backend.app.services.spotify_mcp_service import spotify_service
from backend.app.services.desktop_service import desktop_service
from backend.app.services.voice_core_engine import VoiceCoreEngine, SentencePipeliner
from backend.app.services.task_planner import TaskPlanner, PlanValidationError
from backend.app.services.workflow_engine import WorkflowEngine
from backend.app.services.task_queue_service import task_queue_service
from backend.app.services.phone_mcp_service import phone_mcp_service

router = APIRouter(prefix="/assistant", tags=["Assistant"])


from pydantic import BaseModel
from fastapi.responses import Response
import edge_tts


from backend.app.services.indic_tts_service import indic_tts_engine


class TTSRequest(BaseModel):
    text: str
    voice: Optional[str] = None
    engine: str = "ai4bharat"  # 'ai4bharat' or 'indic_tts'
    gender: str = "female"     # 'female' or 'male'
    language: str = "hi"       # 'hi' or 'en'
    pitch: Optional[str] = None
    rate: Optional[str] = None


class LockTuningRequest(BaseModel):
    pitch: str
    rate: str
    voice: Optional[str] = "hi-IN-SwaraNeural"


@router.post("/tts")
async def generate_speech(request: TTSRequest):
    """
    Generates authentic Indian speech audio (MP3) using AI4Bharat Indic-TTS architecture.
    Supports Hindi, Hinglish, and Indian English with live pitch & rate scrolling and custom locking.
    """
    try:
        audio_bytes = await indic_tts_engine.synthesize_speech(
            text=request.text,
            lang=request.language,
            gender=request.gender,
            pitch=request.pitch,
            rate=request.rate,
            voice=request.voice
        )
        return Response(content=audio_bytes, media_type="audio/mpeg")
    except Exception as e:
        logger.error(f"Indic-TTS generation error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Indic-TTS generation failed: {str(e)}"
        )


@router.get("/tts/tuning")
async def get_voice_tuning() -> Dict[str, Any]:
    """Returns currently locked pitch, rate, and active voice profile."""
    return indic_tts_engine.get_tuning()


@router.post("/tts/tuning")
async def lock_voice_tuning(request: LockTuningRequest) -> Dict[str, Any]:
    """Locks user-adjusted pitch and rate as the global active voice profile."""
    result = indic_tts_engine.lock_tuning(
        pitch=request.pitch,
        rate=request.rate,
        voice=request.voice
    )
    return {"status": "locked", "profile": result}


@router.get("/tts/demo")
async def get_indic_tts_demo(gender: str = "female"):
    """
    Returns an authentic Desi audio demo sample generated with AI4Bharat Indic-TTS.
    """
    demo_text = "नमस्ते! मैं आपका पर्सनल असिस्टेंट आसिस हूँ। आप क्या सुनना या करना चाहेंगे?"
    audio_bytes = await indic_tts_engine.synthesize_speech(
        text=demo_text,
        lang="hi",
        gender=gender
    )
    return Response(content=audio_bytes, media_type="audio/mpeg")


@router.post("/command", response_model=CommandResponse)
async def process_command(request: CommandRequest, db: AsyncSession = Depends(get_db)):
    # 1. Ensure conversation exists
    conv_id = request.conversation_id
    if not conv_id:
        new_conv = Conversation(device_id=request.device_id, title=request.query[:40])
        db.add(new_conv)
        await db.flush()
        conv_id = new_conv.id
    else:
        # Verify existing
        stmt = select(Conversation).where(Conversation.id == conv_id)
        res = await db.execute(stmt)
        if not res.scalar_one_or_none():
            new_conv = Conversation(id=conv_id, device_id=request.device_id, title=request.query[:40])
            db.add(new_conv)
            await db.flush()

    # 2. Store incoming user message
    user_msg = Message(
        conversation_id=conv_id,
        sender="user",
        content=request.query
    )
    db.add(user_msg)
    await db.flush()

    # 3. Check for reusable learned workflow
    matched_wf = await WorkflowEngine.find_matching_workflow(db, request.query)
    if matched_wf:
        logger.info(f"Executing cached learned workflow: {matched_wf.trigger_pattern}")
        validated_plan = TaskPlanner.validate_and_build_plan(
            original_instruction=request.query,
            raw_steps=matched_wf.steps_template,
            priority=3,
            scheduling_decision="ENQUEUE_PRIORITY",
            scheduling_reason="Executing verified learned workflow template"
        )
        task = Task(
            id=validated_plan.task_id,
            conversation_id=conv_id,
            device_id=request.device_id,
            original_instruction=request.query,
            status="queued",
            priority=3,
            scheduling_decision="ENQUEUE_PRIORITY",
            scheduling_reason="Executing verified learned workflow template",
            total_steps=len(validated_plan.steps),
            execution_plan=[s.model_dump() for s in validated_plan.steps]
        )
        db.add(task)

        asst_msg = Message(
            conversation_id=conv_id,
            sender="assistant",
            content=f"Using verified workflow for: {matched_wf.description}",
            intent="reusable_workflow"
        )
        db.add(asst_msg)
        await db.commit()

        enqueue_res = await task_queue_service.enqueue(
            task_id=validated_plan.task_id,
            instruction=request.query,
            priority=3,
            scheduling_decision="ENQUEUE_PRIORITY",
            scheduling_reason="Executing verified learned workflow template",
            steps=[s.model_dump() for s in validated_plan.steps]
        )

        return CommandResponse(
            query=request.query,
            conversation_id=conv_id,
            execution_mode="planned_task",
            response_text=f"Executing learned workflow: {matched_wf.description}",
            priority=3,
            scheduling_decision="ENQUEUE_PRIORITY",
            scheduling_reason="Executing verified learned workflow template",
            queue_status=enqueue_res.get("status", "queued"),
            queue_position=enqueue_res.get("queue_position"),
            task_plan=validated_plan
        )

    # 4. Invoke AI Provider (Gemini)
    try:
        ai_resp = await ai_provider.process_user_query(
            query=request.query,
            conversation_context=[],
            available_tools=[],
            language=request.language
        )
    except Exception as e:
        logger.error(f"AI Provider failure: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to generate execution plan from AI provider."
        )

    # 5. Route based on execution type
    if ai_resp.execution_type == "direct_action" and ai_resp.direct_action_tool:
        tool_name = ai_resp.direct_action_tool
        params = ai_resp.direct_action_params or {}

        # Handle Preemption in Task Queue if critical direct action
        if ai_resp.priority == 1 or ai_resp.scheduling_decision == "PREEMPT_CURRENT":
            await task_queue_service.enqueue(
                task_id=str(uuid.uuid4()),
                instruction=request.query,
                priority=1,
                scheduling_decision="PREEMPT_CURRENT",
                scheduling_reason=ai_resp.scheduling_reason or "Direct critical action preempts running background task"
            )

        # Direct Spotify MCP Server execution
        if tool_name.startswith("spotify_"):
            try:
                if tool_name == "spotify_play":
                    await spotify_service.play(
                        query=params.get("query"),
                        uri=params.get("uri"),
                        item_type=params.get("type", "track")
                    )
                elif tool_name == "spotify_pause":
                    await spotify_service.pause()
                elif tool_name == "spotify_next":
                    await spotify_service.next_track()
                elif tool_name == "spotify_previous":
                    await spotify_service.previous_track()
                elif tool_name == "spotify_set_volume":
                    await spotify_service.set_volume(int(params.get("volume_percent", 50)))
            except Exception as e:
                logger.warning(f"Spotify MCP execution notice: {e}")

        # Direct Phone Controller & Telephony MCP execution
        elif tool_name == "telephony_answer_call":
            try:
                # Pause audio when answering call
                await spotify_service.pause()
                t_res = await phone_mcp_service.answer_call()
                ai_resp.spoken_summary = t_res["spoken_feedback"]
            except Exception as e:
                logger.warning(f"Telephony answer error: {e}")

        elif tool_name == "telephony_reject_call":
            try:
                t_res = await phone_mcp_service.reject_call(send_sms_reason=params.get("send_sms_reason"))
                ai_resp.spoken_summary = t_res["spoken_feedback"]
            except Exception as e:
                logger.warning(f"Telephony reject error: {e}")

        elif tool_name == "telephony_make_call":
            try:
                await spotify_service.pause()
                t_res = await phone_mcp_service.make_call(params.get("contact_name_or_number", "Contact"))
                ai_resp.spoken_summary = t_res["spoken_feedback"]
            except Exception as e:
                logger.warning(f"Telephony call error: {e}")

        # Direct WhatsApp MCP execution
        elif tool_name == "whatsapp_read_messages":
            try:
                wa_res = await phone_mcp_service.read_whatsapp_messages(limit=int(params.get("limit", 3)))
                ai_resp.spoken_summary = wa_res["spoken_feedback"]
            except Exception as e:
                logger.warning(f"WhatsApp MCP error: {e}")

        elif tool_name == "whatsapp_send_message":
            try:
                wa_res = await phone_mcp_service.send_whatsapp_message(
                    recipient=params.get("recipient", "Contact"),
                    message=params.get("message", "")
                )
                ai_resp.spoken_summary = wa_res["spoken_feedback"]
            except Exception as e:
                logger.warning(f"WhatsApp MCP error: {e}")

        # Direct SMS MCP execution
        elif tool_name == "sms_read_messages":
            try:
                sms_res = await phone_mcp_service.read_sms_messages(limit=int(params.get("limit", 3)))
                ai_resp.spoken_summary = sms_res["spoken_feedback"]
            except Exception as e:
                logger.warning(f"SMS MCP error: {e}")

        elif tool_name == "sms_send_message":
            try:
                sms_res = await phone_mcp_service.send_sms(
                    recipient=params.get("recipient", "Contact"),
                    message=params.get("message", "")
                )
                ai_resp.spoken_summary = sms_res["spoken_feedback"]
            except Exception as e:
                logger.warning(f"SMS MCP error: {e}")

        # Direct Email MCP execution
        elif tool_name == "email_read_unread":
            try:
                mail_res = await phone_mcp_service.read_unread_emails(limit=int(params.get("limit", 3)))
                ai_resp.spoken_summary = mail_res["spoken_feedback"]
            except Exception as e:
                logger.warning(f"Email MCP error: {e}")

        elif tool_name == "email_send":
            try:
                mail_res = await phone_mcp_service.send_email(
                    recipient=params.get("recipient", "Contact"),
                    subject=params.get("subject", "Message from ASIS"),
                    body=params.get("body", "")
                )
                ai_resp.spoken_summary = mail_res["spoken_feedback"]
            except Exception as e:
                logger.warning(f"Email MCP error: {e}")

        # Real Desktop Automation on Windows (App Launcher, Browser, Volume, Media)
        elif tool_name in ["app_launcher", "open_app", "desktop_launch"]:
            try:
                app_target = params.get("app_name") or params.get("target") or params.get("query") or ""
                d_res = desktop_service.launch_app(app_target)
                if d_res.get("spoken_feedback"):
                    ai_resp.spoken_summary = d_res["spoken_feedback"]
            except Exception as e:
                logger.warning(f"Desktop app launch error: {e}")

        elif tool_name in ["desktop_web_search", "web_search", "google_search"]:
            try:
                q_search = params.get("query") or request.query
                d_res = desktop_service.search_web(q_search)
                if d_res.get("spoken_feedback"):
                    ai_resp.spoken_summary = d_res["spoken_feedback"]
            except Exception as e:
                logger.warning(f"Desktop search error: {e}")

        elif tool_name in ["desktop_open_url", "open_url"]:
            try:
                target_url = params.get("url") or ""
                d_res = desktop_service.open_url(target_url)
                if d_res.get("spoken_feedback"):
                    ai_resp.spoken_summary = d_res["spoken_feedback"]
            except Exception as e:
                logger.warning(f"Desktop open URL error: {e}")

        elif tool_name in ["navigation"]:
            try:
                dest = params.get("destination") or ""
                if dest:
                    desktop_service.open_url(f"https://www.google.com/maps/search/{dest}")
                    ai_resp.spoken_summary = f"Opening navigation to {dest} on your screen."
            except Exception as e:
                logger.warning(f"Desktop navigation error: {e}")

        elif tool_name in ["media_control", "desktop_media"]:
            try:
                act = params.get("action", "toggle")
                desktop_service.media_control(act)
            except Exception as e:
                logger.warning(f"Desktop media control error: {e}")

        elif tool_name in ["system_settings", "desktop_volume"]:
            try:
                setting = params.get("setting", "")
                if setting == "volume" or "volume" in tool_name:
                    act = params.get("action", "set")
                    val = params.get("value") or params.get("volume_percent")
                    lvl = int(val) if val and str(val).isdigit() else None
                    desktop_service.adjust_volume(act, level=lvl)
            except Exception as e:
                logger.warning(f"Desktop system setting error: {e}")

        direct_payload = DirectExecutionPayload(
            tool_name=tool_name,
            action=params.get("action", "execute"),
            parameters=params,
            spoken_feedback=ai_resp.spoken_summary
        )
        asst_msg = Message(
            conversation_id=conv_id,
            sender="assistant",
            content=ai_resp.spoken_summary,
            intent=ai_resp.intent
        )
        db.add(asst_msg)
        await db.commit()

        return CommandResponse(
            query=request.query,
            conversation_id=conv_id,
            execution_mode="direct_action",
            response_text=ai_resp.spoken_summary,
            priority=ai_resp.priority,
            scheduling_decision=ai_resp.scheduling_decision,
            scheduling_reason=ai_resp.scheduling_reason,
            queue_status="executing",
            direct_action=direct_payload
        )

    elif ai_resp.execution_type == "task_plan" and ai_resp.planned_steps:
        try:
            validated_plan = TaskPlanner.validate_and_build_plan(
                original_instruction=request.query,
                raw_steps=ai_resp.planned_steps,
                priority=ai_resp.priority,
                scheduling_decision=ai_resp.scheduling_decision,
                scheduling_reason=ai_resp.scheduling_reason
            )
        except PlanValidationError as pve:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(pve))

        task_status = "awaiting_confirmation" if validated_plan.requires_user_confirmation else "queued"
        task = Task(
            id=validated_plan.task_id,
            conversation_id=conv_id,
            device_id=request.device_id,
            original_instruction=request.query,
            status=task_status,
            priority=validated_plan.priority,
            scheduling_decision=validated_plan.scheduling_decision,
            scheduling_reason=validated_plan.scheduling_reason,
            total_steps=len(validated_plan.steps),
            execution_plan=[s.model_dump() for s in validated_plan.steps]
        )
        db.add(task)

        asst_msg = Message(
            conversation_id=conv_id,
            sender="assistant",
            content=ai_resp.spoken_summary,
            intent=ai_resp.intent
        )
        db.add(asst_msg)
        await db.commit()

        queue_position = None
        if not validated_plan.requires_user_confirmation:
            enqueue_res = await task_queue_service.enqueue(
                task_id=validated_plan.task_id,
                instruction=request.query,
                priority=validated_plan.priority,
                scheduling_decision=validated_plan.scheduling_decision,
                scheduling_reason=validated_plan.scheduling_reason,
                steps=[s.model_dump() for s in validated_plan.steps]
            )
            task_status = enqueue_res.get("status", "queued")
            queue_position = enqueue_res.get("queue_position")

        return CommandResponse(
            query=request.query,
            conversation_id=conv_id,
            execution_mode="planned_task",
            response_text=ai_resp.spoken_summary,
            priority=validated_plan.priority,
            scheduling_decision=validated_plan.scheduling_decision,
            scheduling_reason=validated_plan.scheduling_reason,
            queue_status=task_status,
            queue_position=queue_position,
            task_plan=validated_plan
        )

    # Default direct answer
    asst_msg = Message(
        conversation_id=conv_id,
        sender="assistant",
        content=ai_resp.spoken_summary,
        intent=ai_resp.intent
    )
    db.add(asst_msg)
    await db.commit()

    return CommandResponse(
        query=request.query,
        conversation_id=conv_id,
        execution_mode="direct_answer",
        response_text=ai_resp.spoken_summary,
        priority=ai_resp.priority,
        scheduling_decision=ai_resp.scheduling_decision,
        scheduling_reason=ai_resp.scheduling_reason,
        queue_status="completed"
    )
