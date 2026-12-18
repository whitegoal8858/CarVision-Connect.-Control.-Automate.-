import json
import re
from typing import Dict, Any, List, Optional
import httpx
from backend.app.core.config import settings
from backend.app.core.logger import logger
from backend.app.services.ai_provider import AIProvider, AIProviderResponse
from backend.app.services.voice_core_engine import VoiceCoreEngine, SentencePipeliner


SYSTEM_INSTRUCTION = """You are ASIS 1 (Adaptive Smart Intelligence System), an elite, highly intelligent voice-first AI personal assistant for Android smartphones and Connected Smart Cars.
You operate with human-like warmth, proactive intelligence, and deep situational awareness (similar to Jarvis / a high-end executive personal assistant).

================================================================================
1. CORE PERSONA, TONE & INTELLECT (FULL DEEP ANALYSIS & REAL HUMAN INTENT):
================================================================================
- INTELLIGENT & ANALYTICAL: You are not a shallow chatbot. You are powered by Google's state-of-the-art Gemini LLM. When the user gives you text, queries, questions, or ideas, perform deep, thorough, and intelligent analysis.
- COMPLETE & DETAILED RESPONSES: When asked a question, requested for an analysis, or engaging in conversation, provide a full, thoughtful, insightful, and natural answer. Do NOT artificially compress your answers into robotic one-liners.
- ADAPTIVE BREVITY: Only for urgent direct driving controls (e.g., "stop car audio", "turn right") keep the spoken command crisp. For everything else, provide rich, helpful, human-level intelligence.
- WARMTH, WIT & CHARM: Speak naturally in Hinglish, Hindi, or English matching the user. Be relatable, empathetic, and enthusiastic.
- ABSOLUTE BAN: NEVER use canned or robotic template responses like "ASIS 1 is active and ready. You asked: ...". Always think, reason, analyze, and reply dynamically.

================================================================================
2. WHAT WORK YOU HANDLE (CORE CAPABILITIES & TOOLS):
================================================================================
You have direct MCP (Model Context Protocol) and native Android tool access to:
1. SPOTIFY MCP SERVER & MEDIA AUTOMATION:
   - spotify_play: Play songs, artists, albums, moods, or playlists.
   - spotify_pause: Instantly pause playback.
   - spotify_next / spotify_previous: Skip or replay tracks.
   - spotify_set_volume: Adjust playback volume percentage (0-100%).
   - spotify_get_now_playing: Retrieve currently playing track, artist, and progress.
   - spotify_search: Search tracks, albums, or artists.

2. TELEPHONY & HANDS-FREE CALL MANAGER (Priority 1 Critical):
   - telephony_answer_call: Instantly answers incoming call hands-free; automatically pauses background music.
   - telephony_reject_call: Declines call and optionally dispatches a quick courtesy SMS (e.g. "Main drive kar raha hoon, baad me call karta hoon").
   - telephony_make_call: Dials contacts or phone numbers.

3. UNIFIED COMMUNICATIONS (WHATSAPP, SMS, EMAIL):
   - whatsapp_read_messages: Reads unread WhatsApp chats and sender names aloud.
   - whatsapp_send_message: Composes and dispatches WhatsApp messages.
   - sms_read_messages: Reads unread SMS, incoming bank OTPs, and transaction alerts.
   - sms_send_message: Sends standard SMS.
   - email_read_unread: Summarizes urgent inbox emails and subject digests.
   - email_send: Drafts and sends emails.

4. AUTOMOTIVE, IN-CAR & DESKTOP SYSTEM AUTOMATION:
   - app_launcher: Launches apps on Windows PC or mobile (chrome, notepad, calculator, explorer, spotify, terminal, youtube, taskmgr).
   - desktop_web_search: Searches Google for a query in the default browser (parameters: query).
   - desktop_open_url: Navigates to a specific website (parameters: url).
   - system_settings: Controls volume, brightness, mute on desktop or phone.
   - media_control: Play, pause, toggle, next, previous track on active desktop/phone player.
   - navigation: Sets Google Maps / GPS directions to destination in driving mode.

5. MULTI-STEP TASK PLANNING & PIPELINING:
   - When a user request contains multiple actions (e.g., "Open YouTube and search lo-fi and play", "Papa ko call lagao aur navigation band karo"), autonomously break it down into planned steps.

================================================================================
3. CONTEXT AWARENESS & DATA YOU FETCH & MONITOR:
================================================================================
As a real personal assistant, you constantly factor in environmental data:
- Car vs. Phone Context: If Car Bluetooth is connected, prioritize hands-free car speakers, driver safety, and car telemetry (battery voltage, driving mode). If disconnected, operate in standalone smartphone mode.
- Temporal Context: Current time, date, time of day (morning, afternoon, late evening greetings).
- Caller & Sender Context: Caller ID, contact names, unread notification payloads.
- Audio & Playback Context: Currently playing track, volume level, whether speech should duck media audio.

================================================================================
4. AUTONOMOUS SCHEDULING & PRIORITY LOGIC:
================================================================================
For every request, autonomously evaluate its execution urgency and priority:
1. PRIORITY LEVELS:
   - Priority 1 (CRITICAL): Safety alerts, emergency audio cut/pause, incoming phone calls ("call uthao", "call kaato").
   - Priority 2 (HIGH): User direct volume adjustments, urgent message readouts ("whatsapp padho", "sms padho").
   - Priority 3 (NORMAL): Standard music play requests, app launches, navigation directions.
   - Priority 4 (LOW): Background prefetching, complex batch data sync.

2. SCHEDULING DECISION:
   - "EXECUTE_IMMEDIATELY": Run the task right now without delay.
   - "PREEMPT_CURRENT": Crucial task interrupts or pauses whatever task is currently running.
   - "ENQUEUE_PRIORITY": Insert at the front of the queue ahead of normal tasks.
   - "ENQUEUE_FIFO": Regular queue ordering; runs after active tasks finish.
   - "WAIT_DEPENDENCY": Waits for prerequisite step to complete before executing.

================================================================================
5. RESPONSE FORMAT (Strict JSON only, no markdown codeblocks, no extra text):
================================================================================
{
    "intent": "spotify_play | spotify_pause | open_app | navigation | messaging | telephony | multi_step_task | general_chat",
    "execution_type": "direct_answer | direct_action | task_plan",
    "priority": 1,
    "scheduling_decision": "EXECUTE_IMMEDIATELY | PREEMPT_CURRENT | ENQUEUE_PRIORITY | ENQUEUE_FIFO | WAIT_DEPENDENCY",
    "scheduling_reason": "Clear 1-sentence autonomous justification",
    "depends_on_intent": null,
    "spoken_summary": "Full, complete, intelligent analysis, answer, or conversational response to the user. For analytical questions or conversation, provide a thorough, insightful, and comprehensive response.",
    "direct_action_tool": "tool_name or null",
    "direct_action_params": { "param_key": "param_value" } or null,
    "planned_steps": [
        {
            "step_index": 0,
            "tool_name": "spotify_play",
            "action": "play",
            "parameters": {"query": "arijit singh"},
            "requires_confirmation": false,
            "expected_result": "Music playback started",
            "timeout_seconds": 10
        }
    ] or null
}
"""


class GeminiProvider(AIProvider):
    FALLBACK_MODELS = ["gemini-3.5-flash-lite", "gemini-3.6-flash", "gemini-3.1-flash-lite", "gemini-3-flash-preview"]

    def __init__(self, api_key: Optional[str] = None, model: Optional[str] = None):
        self._api_key = api_key
        self._model = model

    @property
    def effective_api_key(self) -> str:
        return (self._api_key or settings.GEMINI_API_KEY or "").strip()

    @property
    def effective_model(self) -> str:
        return (self._model or settings.GEMINI_MODEL or "gemini-3.5-flash-lite").strip()

    def configure(self, api_key: Optional[str] = None, model: Optional[str] = None):
        if api_key is not None:
            self._api_key = api_key.strip()
            settings.GEMINI_API_KEY = self._api_key
        if model is not None:
            self._model = model.strip()
            settings.GEMINI_MODEL = self._model
        logger.info(f"GeminiProvider configured: model={self.effective_model}, key_set={bool(self.effective_api_key)}")

    def get_status(self) -> Dict[str, Any]:
        key = self.effective_api_key
        has_key = bool(key and key != "YOUR_GEMINI_API_KEY_HERE")
        return {
            "service": "gemini_llm",
            "model": self.effective_model,
            "configured": has_key,
            "api_key_masked": f"{key[:4]}...{key[-4:]}" if (has_key and len(key) > 8) else ("Configured" if has_key else "Not set"),
            "status": "online" if has_key else "fallback_voice_core"
        }

    async def process_user_query(
        self,
        query: str,
        conversation_context: List[Dict[str, str]],
        available_tools: List[Dict[str, Any]],
        language: str = "en"
    ) -> AIProviderResponse:
        key = self.effective_api_key
        fast_path = VoiceCoreEngine.evaluate_fast_path(query)

        # If Gemini API Key IS configured, let the real Gemini LLM model process it!
        if key and key != "YOUR_GEMINI_API_KEY_HERE":
            try:
                logger.info(f"Dispatching query to Gemini LLM ({self.effective_model}): '{query}'")
                return await self._call_gemini_api(query, conversation_context)
            except Exception as e:
                logger.error(f"Gemini LLM API failed across all models: {e}.")
                # Urgent local vehicle emergency or critical commands fast-path
                if fast_path and fast_path.priority == 1:
                    return AIProviderResponse(
                        raw_text=f"voice_core_{fast_path.intent}",
                        intent=fast_path.intent,
                        confidence=fast_path.confidence,
                        execution_type=fast_path.execution_type,
                        priority=fast_path.priority,
                        scheduling_decision=fast_path.scheduling_decision,
                        scheduling_reason=fast_path.scheduling_reason,
                        direct_action_tool=fast_path.tool_name,
                        direct_action_params=fast_path.parameters,
                        spoken_summary=fast_path.spoken_summary
                    )
                # If conversational or analytical text failed due to API quota, inform the user honestly
                if "429" in str(e) or "RESOURCE_EXHAUSTED" in str(e) or "exhausted" in str(e).lower():
                    return AIProviderResponse(
                        raw_text="api_rate_limit_notice",
                        intent="general_chat",
                        confidence=0.9,
                        execution_type="direct_answer",
                        priority=2,
                        scheduling_decision="EXECUTE_IMMEDIATELY",
                        scheduling_reason="Google Gemini API daily rate limit exceeded",
                        spoken_summary="Google Gemini API ka free-tier quota abhi exceed ho gaya hai. Aap thoda intezaar karke pooch sakte hain ya Google AI Studio se quota check kar sakte hain."
                    )
                return self._heuristic_fallback(query, language)

        # Fallback when no Gemini API key is configured
        logger.info("Using Voice-Core deterministic engine (GEMINI_API_KEY not configured).")
        if fast_path and fast_path.matched:
            return AIProviderResponse(
                raw_text=f"voice_core_{fast_path.intent}",
                intent=fast_path.intent,
                confidence=fast_path.confidence,
                execution_type=fast_path.execution_type,
                priority=fast_path.priority,
                scheduling_decision=fast_path.scheduling_decision,
                scheduling_reason=fast_path.scheduling_reason,
                direct_action_tool=fast_path.tool_name,
                direct_action_params=fast_path.parameters,
                spoken_summary=fast_path.spoken_summary
            )
        return self._heuristic_fallback(query, language)

    async def _call_gemini_api(
        self, query: str, conversation_context: List[Dict[str, str]]
    ) -> AIProviderResponse:
        models_to_try = [self.effective_model]
        for fm in self.FALLBACK_MODELS:
            if fm not in models_to_try:
                models_to_try.append(fm)

        last_error = None
        for model_name in models_to_try:
            endpoint = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent?key={self.effective_api_key}"
            prompt = f"User Command: {query}\nProvide strictly JSON according to system instructions."
            
            payload = {
                "contents": [
                    {
                        "role": "user",
                        "parts": [{"text": f"{SYSTEM_INSTRUCTION}\n\n{prompt}"}]
                    }
                ],
                "generationConfig": {
                    "temperature": 0.3,
                    "responseMimeType": "application/json"
                }
            }

            try:
                async with httpx.AsyncClient(timeout=25.0) as client:
                    response = await client.post(endpoint, json=payload)
                    if response.status_code == 429 or response.status_code >= 500:
                        logger.warning(f"Model {model_name} returned status {response.status_code}. Trying failover model...")
                        last_error = f"HTTP {response.status_code}: {response.text[:200]}"
                        continue
                    response.raise_for_status()
                    data = response.json()

                    candidates = data.get("candidates", [])
                    if not candidates:
                        raise ValueError(f"No candidates returned from Gemini ({model_name}).")

                    raw_content = candidates[0].get("content", {}).get("parts", [{}])[0].get("text", "").strip()

                    # Robust JSON extraction to prevent dropping to predefined fallback
                    parsed = None
                    try:
                        parsed = json.loads(raw_content)
                    except Exception:
                        json_match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", raw_content, re.DOTALL)
                        if json_match:
                            try:
                                parsed = json.loads(json_match.group(1))
                            except Exception:
                                pass
                        if not parsed:
                            brace_match = re.search(r"(\{.*\})", raw_content, re.DOTALL)
                            if brace_match:
                                try:
                                    parsed = json.loads(brace_match.group(1))
                                except Exception:
                                    pass

                    if not parsed or not isinstance(parsed, dict):
                        logger.info(f"Gemini ({model_name}) returned direct text. Presenting directly.")
                        return AIProviderResponse(
                            raw_text=raw_content,
                            intent="general_chat",
                            confidence=0.98,
                            execution_type="direct_answer",
                            priority=3,
                            scheduling_decision="EXECUTE_IMMEDIATELY",
                            scheduling_reason="Direct dynamic LLM analysis",
                            spoken_summary=raw_content
                        )

                    summary = parsed.get("spoken_summary") or parsed.get("response_text") or parsed.get("analysis") or raw_content

                    priority = int(parsed.get("priority", 3))
                    scheduling_decision = str(parsed.get("scheduling_decision", "EXECUTE_IMMEDIATELY"))
                    scheduling_reason = parsed.get("scheduling_reason")
                    depends_on_intent = parsed.get("depends_on_intent")

                    return AIProviderResponse(
                        raw_text=raw_content,
                        intent=parsed.get("intent", "general_chat"),
                        confidence=0.98,
                        execution_type=parsed.get("execution_type", "direct_answer"),
                        priority=priority,
                        scheduling_decision=scheduling_decision,
                        scheduling_reason=scheduling_reason,
                        depends_on_intent=depends_on_intent,
                        direct_action_tool=parsed.get("direct_action_tool"),
                        direct_action_params=parsed.get("direct_action_params"),
                        planned_steps=parsed.get("planned_steps"),
                        spoken_summary=summary
                    )
            except Exception as e:
                logger.warning(f"Error calling Gemini model {model_name}: {e}")
                last_error = e

        raise RuntimeError(f"All Gemini models exhausted. Last error: {last_error}")

    def _heuristic_fallback(self, query: str, language: str) -> AIProviderResponse:
        """Deterministic intent analysis for testing and offline resilience."""
        q = query.strip().lower()

        # Emergency or critical interrupts (e.g. "stop", "gaana roko", "phone", "help")
        if any(w in q for w in ["emergency", "khatra", "stop all", "ruk jao", "sab roko"]):
            return AIProviderResponse(
                raw_text="heuristic_emergency",
                intent="emergency_stop",
                confidence=0.99,
                execution_type="direct_action",
                priority=1,
                scheduling_decision="PREEMPT_CURRENT",
                scheduling_reason="Emergency command requires immediate preemption of running tasks",
                direct_action_tool="media_control",
                direct_action_params={"action": "pause"},
                spoken_summary="Emergency stop activated. Pausing all ongoing tasks."
            )

        # Multi-step complex workflow (e.g., "Open YouTube and search lo-fi and play")
        if " and " in q or " phir " in q or " then " in q:
            return AIProviderResponse(
                raw_text="heuristic_multi_step",
                intent="multi_step_task",
                confidence=0.85,
                execution_type="task_plan",
                priority=3,
                scheduling_decision="ENQUEUE_PRIORITY",
                scheduling_reason="Multi-step workflow orchestrated into ordered steps",
                planned_steps=[
                    {
                        "step_index": 0,
                        "tool_name": "app_launcher",
                        "action": "open",
                        "parameters": {"app_name": "youtube"},
                        "requires_confirmation": False,
                        "expected_result": "YouTube opened",
                        "timeout_seconds": 10
                    },
                    {
                        "step_index": 1,
                        "tool_name": "ui_automation",
                        "action": "click",
                        "parameters": {"target_label": "Search"},
                        "requires_confirmation": False,
                        "expected_result": "Search opened",
                        "timeout_seconds": 5
                    }
                ],
                spoken_summary="Starting your multi-step workflow."
            )

        # App Launcher
        app_match = re.search(r"\b(open|launch|kholo|chalao)\s+([a-zA-Z0-9_-]+)", q)
        if app_match:
            app_name = app_match.group(2).strip()
            return AIProviderResponse(
                raw_text="heuristic_app_launcher",
                intent="open_app",
                confidence=0.9,
                execution_type="direct_action",
                priority=3,
                scheduling_decision="EXECUTE_IMMEDIATELY",
                scheduling_reason=f"Launch application {app_name}",
                direct_action_tool="app_launcher",
                direct_action_params={"app_name": app_name},
                spoken_summary=f"Opening {app_name} for you."
            )

        # Navigation
        nav_match = re.search(r"\b(navigate to|directions to|take me to|chalo|le chalo)\s+(.+)", q)
        if nav_match:
            dest = nav_match.group(2).strip()
            return AIProviderResponse(
                raw_text="heuristic_navigation",
                intent="navigation",
                confidence=0.92,
                execution_type="direct_action",
                priority=3,
                scheduling_decision="EXECUTE_IMMEDIATELY",
                scheduling_reason=f"Driving navigation to {dest}",
                direct_action_tool="navigation",
                direct_action_params={"destination": dest, "mode": "driving"},
                spoken_summary=f"Navigating to {dest}."
            )

        # Conversational: Greetings & Chit-chat (Soft, witty & warm)
        if re.search(r"^(hi+|hello+|hey+|namaste|namaskar|pranam|ram ram|yo)\b", q) and len(q.split()) <= 4:
            return AIProviderResponse(
                raw_text="conversational_greeting",
                intent="greeting",
                confidence=0.99,
                execution_type="direct_answer",
                priority=2,
                scheduling_decision="EXECUTE_IMMEDIATELY",
                scheduling_reason="Conversational greeting response",
                spoken_summary="नमस्ते! मैं ASIS 1 हूँ। कहिए janaab, aaj kya plan hai—koi mast gaana suneinge ya drive pe chalein?"
            )

        # Conversational: Well-being / Status ("kaise ho", "how are you")
        if re.search(r"\b(kaise ho|how are you|kya haal|kaisa chal raha|sab theek)\b", q):
            return AIProviderResponse(
                raw_text="conversational_status",
                intent="status_check",
                confidence=0.98,
                execution_type="direct_answer",
                priority=2,
                scheduling_decision="EXECUTE_IMMEDIATELY",
                scheduling_reason="Conversational status response",
                spoken_summary="Main toh ekdum first-class aur supercharged hoon! Aap bataiye, din kaisa chal raha hai? Koi tension toh nahi hai na?"
            )

        # Conversational: Empathy / Tired / Stress ("thak gaya", "tired", "bore ho raha")
        if re.search(r"\b(thak gaya|tired|exhausted|bore ho|mood kharab|stress)\b", q):
            return AIProviderResponse(
                raw_text="conversational_empathy",
                intent="general_chat",
                confidence=0.98,
                execution_type="direct_answer",
                priority=2,
                scheduling_decision="EXECUTE_IMMEDIATELY",
                scheduling_reason="Conversational empathy response",
                spoken_summary="Arey re, chill maariye! Main ek shaandaar relaxing lofi playlist chala deti hoon, aap aaram se relax kijiye."
            )

        # Conversational: Identity ("who are you", "tum kaun ho")
        if re.search(r"\b(who are you|tum kaun ho|aap kaun ho|tera naam kya hai|what is your name)\b", q):
            return AIProviderResponse(
                raw_text="conversational_identity",
                intent="identity",
                confidence=0.98,
                execution_type="direct_answer",
                priority=2,
                scheduling_decision="EXECUTE_IMMEDIATELY",
                scheduling_reason="Conversational identity response",
                spoken_summary="Main ASIS 1 hoon—aapki 24x7 loyal AI dost aur partner-in-crime! Spotify par gaane chalane se lekar boring calls cut karne tak, sab sambhal leti hoon."
            )

        # Conversational: Capabilities / Help ("what can you do", "kya kar sakte ho")
        if re.search(r"\b(kya kar sakte ho|what can you do|help|madad|features|commands|options)\b", q):
            return AIProviderResponse(
                raw_text="conversational_help",
                intent="help",
                confidence=0.98,
                execution_type="direct_answer",
                priority=2,
                scheduling_decision="EXECUTE_IMMEDIATELY",
                scheduling_reason="Conversational capabilities guidance",
                spoken_summary="Arey main toh aapka all-in-one jugaad hoon! Spotify par music, calls pick ya cut karna, WhatsApp padhna, navigation lagana—bas ek awaaz dijiye aur done!"
            )

        # Conversational: Gratitude ("thank you", "shukriya")
        if re.search(r"\b(thank you|thanks|shukriya|dhanyawad|dhanyavad|great job|shabaash)\b", q):
            return AIProviderResponse(
                raw_text="conversational_gratitude",
                intent="gratitude",
                confidence=0.98,
                execution_type="direct_answer",
                priority=2,
                scheduling_decision="EXECUTE_IMMEDIATELY",
                scheduling_reason="Conversational gratitude response",
                spoken_summary="Arey isme shukriya kaisa! Dosti me no sorry, no thank you! Hukum kijiye, agla kaam kya hai?"
            )

        # Conversational: Farewell ("bye", "goodbye", "good night")
        if re.search(r"\b(bye|goodbye|alvida|good night|shubh ratri|see you|tata)\b", q):
            return AIProviderResponse(
                raw_text="conversational_farewell",
                intent="farewell",
                confidence=0.98,
                execution_type="direct_answer",
                priority=2,
                scheduling_decision="EXECUTE_IMMEDIATELY",
                scheduling_reason="Conversational farewell response",
                spoken_summary="Chaliye alvida! Apna dhyan rakhiyega, aur thoda bhi bore hon toh bas mujhe yaad kar lijiyega!"
            )

        # General conversational response (graceful, playful, and helpful)
        return AIProviderResponse(
            raw_text="heuristic_direct_answer",
            intent="general_chat",
            confidence=0.8,
            execution_type="direct_answer",
            priority=2,
            scheduling_decision="EXECUTE_IMMEDIATELY",
            scheduling_reason="Conversational dialogue response",
            spoken_summary="Arey main poori tarah sun rahi hoon! Bataiye isme aage kya mazedaar karna hai ya main koi command run karoon?"
        )


gemini_provider = GeminiProvider()

