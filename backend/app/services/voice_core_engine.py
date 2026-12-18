import re
from typing import Dict, Any, List, Optional
from pydantic import BaseModel


class FastPathMatch(BaseModel):
    matched: bool
    intent: str
    tool_name: str
    action: str
    parameters: Dict[str, Any] = {}
    confidence: float
    spoken_summary: str
    execution_type: str = "direct_action"
    priority: int = 2
    scheduling_decision: str = "EXECUTE_IMMEDIATELY"
    scheduling_reason: Optional[str] = None


class VoiceCoreNormalizer:
    """
    Text normalization, filler stripping, and pattern matching
    inspired by https://github.com/whitegoal8858/Voice-Core (fast-path & normalize).
    """

    SKIP_PHRASES = [
        r"^(hey|hi|hello|ok|okay|sun na|arrey|bhai|bhaiya|asis|alexa|siri|google)\b",
        r"\b(please|can you|could you|would you|zara|kripya|ek baar)\b",
    ]

    @classmethod
    def fold_and_clean(cls, text: str) -> str:
        cleaned = text.lower().strip()
        for pattern in cls.SKIP_PHRASES:
            cleaned = re.sub(pattern, "", cleaned, flags=re.IGNORECASE)
        cleaned = re.sub(r"\s+", " ", cleaned).strip()
        return cleaned


class VoiceCoreEngine:
    """
    Fast-path Intent Engine and Slot Extractor from Voice-Core architecture.
    Achieves < 1ms deterministic intent resolution with high accuracy.
    """

    @classmethod
    def evaluate_fast_path(cls, raw_query: str) -> Optional[FastPathMatch]:
        clean = VoiceCoreNormalizer.fold_and_clean(raw_query)
        q_raw = raw_query.lower()

        # Multi-step tasks must be delegated to the Multi-Step Task Planner!
        if " and " in q_raw or " then " in q_raw or " phir " in q_raw:
            return None

        # 0. CONVERSATIONAL & GREETING FAST PATH (< 1ms instant warm & witty reply)
        # Handle greetings: "hi", "hii", "hello", "hey", "namaste", "pranam"
        if re.search(r"^(hi+|hello+|hey+|namaste|namaskar|pranam|ram ram|yo)\b", q_raw) and len(q_raw.split()) <= 4:
            return FastPathMatch(
                matched=True,
                intent="greeting",
                tool_name="conversational",
                action="greet",
                confidence=0.99,
                spoken_summary="नमस्ते! मैं ASIS 1 हूँ। कहिए janaab, aaj kya plan hai—koi mast gaana suneinge ya drive pe chalein?",
                priority=2,
                scheduling_decision="EXECUTE_IMMEDIATELY",
                scheduling_reason="Direct conversational greeting response"
            )

        # Well-being / Status: "kaise ho", "how are you", "kya haal hai"
        if re.search(r"\b(kaise ho|how are you|kya haal|kaisa chal raha|sab theek)\b", q_raw):
            return FastPathMatch(
                matched=True,
                intent="status_check",
                tool_name="conversational",
                action="status",
                confidence=0.98,
                spoken_summary="Main toh ekdum first-class aur supercharged hoon! Aap bataiye, din kaisa chal raha hai? Koi tension toh nahi hai na?",
                priority=2,
                scheduling_decision="EXECUTE_IMMEDIATELY",
                scheduling_reason="Conversational status response"
            )

        # Empathy: "thak gaya", "tired", "bore ho raha"
        if re.search(r"\b(thak gaya|tired|exhausted|bore ho|mood kharab|stress)\b", q_raw):
            return FastPathMatch(
                matched=True,
                intent="general_chat",
                tool_name="conversational",
                action="empathy",
                confidence=0.98,
                spoken_summary="Arey re, chill maariye! Main ek shaandaar relaxing lofi playlist chala deti hoon, aap aaram se relax kijiye.",
                priority=2,
                scheduling_decision="EXECUTE_IMMEDIATELY",
                scheduling_reason="Conversational empathy response"
            )

        # Identity: "who are you", "tum kaun ho", "aap kaun ho"
        if re.search(r"\b(who are you|tum kaun ho|aap kaun ho|tera naam kya hai|what is your name)\b", q_raw):
            return FastPathMatch(
                matched=True,
                intent="identity",
                tool_name="conversational",
                action="identity",
                confidence=0.98,
                spoken_summary="Main ASIS 1 hoon—aapki 24x7 loyal AI dost aur partner-in-crime! Spotify par gaane chalane se lekar boring calls cut karne tak, sab sambhal leti hoon.",
                priority=2,
                scheduling_decision="EXECUTE_IMMEDIATELY",
                scheduling_reason="Conversational identity response"
            )

        # Gratitude: "thank you", "thanks", "shukriya", "dhanyawad"
        if re.search(r"\b(thank you|thanks|shukriya|dhanyawad|dhanyavad)\b", q_raw):
            return FastPathMatch(
                matched=True,
                intent="gratitude",
                tool_name="conversational",
                action="gratitude",
                confidence=0.98,
                spoken_summary="Arey isme shukriya kaisa! Dosti me no sorry, no thank you! Hukum kijiye, agla kaam kya hai?",
                priority=2,
                scheduling_decision="EXECUTE_IMMEDIATELY",
                scheduling_reason="Conversational gratitude response"
            )

        # 1. APP LAUNCHER (Explicit Open/Launch)
        # e.g. "open spotify", "launch maps", "kholo youtube"
        app_match = re.search(r"^(?:open|launch|kholo)\s+([a-zA-Z0-9_\-\s]+)$", clean)
        if app_match:
            app_name = app_match.group(1).strip()
            return FastPathMatch(
                matched=True,
                intent="open_app",
                tool_name="app_launcher",
                action="open",
                parameters={"app_name": app_name},
                confidence=0.98,
                spoken_summary=f"Opening {app_name} for you.",
                priority=3,
                scheduling_decision="EXECUTE_IMMEDIATELY",
                scheduling_reason=f"Launch application {app_name}"
            )

        # 2. SPOTIFY CONTROLS (Pause, Stop, Next, Previous)
        if any(w in clean for w in ["pause", "stop song", "stop music", "roko", "gaana roko", "band karo"]):
            return FastPathMatch(
                matched=True,
                intent="spotify_pause",
                tool_name="spotify_pause",
                action="pause",
                confidence=0.99,
                spoken_summary="Pausing music.",
                priority=1,
                scheduling_decision="PREEMPT_CURRENT",
                scheduling_reason="Immediate audio mute/pause takes critical precedence"
            )

        if any(w in clean for w in ["next song", "next track", "skip", "agla gaana", "aage badhao", "next"]):
            return FastPathMatch(
                matched=True,
                intent="spotify_next",
                tool_name="spotify_next",
                action="next",
                confidence=0.99,
                spoken_summary="Playing next track.",
                priority=2,
                scheduling_decision="EXECUTE_IMMEDIATELY",
                scheduling_reason="Direct media navigation"
            )

        if any(w in clean for w in ["previous song", "previous track", "pichla gaana", "peeche karo", "previous"]):
            return FastPathMatch(
                matched=True,
                intent="spotify_previous",
                tool_name="spotify_previous",
                action="previous",
                confidence=0.99,
                spoken_summary="Playing previous track.",
                priority=2,
                scheduling_decision="EXECUTE_IMMEDIATELY",
                scheduling_reason="Direct media navigation"
            )

        # 3. VOLUME CONTROL WITH LEVEL EXTRACTION
        vol_match = re.search(r"\b(?:volume|awaz)\s*(?:to|set to|par)?\s*(\d+)", clean)
        if vol_match:
            vol_val = int(vol_match.group(1))
            return FastPathMatch(
                matched=True,
                intent="spotify_volume",
                tool_name="spotify_set_volume",
                action="set_volume",
                parameters={"volume_percent": vol_val},
                confidence=0.98,
                spoken_summary=f"Volume set to {vol_val}%.",
                priority=2,
                scheduling_decision="EXECUTE_IMMEDIATELY",
                scheduling_reason="Immediate volume adjustment"
            )

        # 4. SPOTIFY MUSIC PLAYBACK INTENTS (Rich Slot Extraction)
        # e.g. "play Arijit Singh on spotify", "spotify pe lofi chalao", "play bohemian rhapsody"
        if any(w in clean for w in ["play", "chalao", "bajao", "suno", "on spotify", "spotify pe"]):
            target = clean
            for rm in ["play", "chalao", "bajao", "gaana", "suno", "on spotify", "spotify pe", "song", "music", "track"]:
                target = target.replace(rm, "")
            target = target.strip()
            if not target:
                target = "top songs"

            return FastPathMatch(
                matched=True,
                intent="spotify_play",
                tool_name="spotify_play",
                action="play",
                parameters={"query": target, "type": "track"},
                confidence=0.98,
                spoken_summary=f"Playing {target} on Spotify."
            )

        # 5. NOW PLAYING QUERY
        if any(w in clean for w in ["what is playing", "kaun sa gaana", "current song", "song name"]):
            return FastPathMatch(
                matched=True,
                intent="spotify_now_playing",
                tool_name="spotify_get_now_playing",
                action="get_now_playing",
                confidence=0.95,
                spoken_summary="Checking currently playing song."
            )

        # 6. TIME / DATE QUERY
        if any(w in clean for w in ["what time", "time kya", "kitna baje", "samay kya hai"]):
            return FastPathMatch(
                matched=True,
                intent="get_time",
                tool_name="system_clock",
                action="get_time",
                confidence=0.95,
                spoken_summary="Checking current time."
            )

        # 7. TELEPHONY CONTROLS (Answer & Reject Incoming Call) - Priority 1 CRITICAL
        if any(w in clean for w in ["call uthao", "phone uthao", "answer call", "pick up", "accept call", "pick the call"]):
            return FastPathMatch(
                matched=True,
                intent="telephony_answer",
                tool_name="telephony_answer_call",
                action="answer",
                confidence=0.99,
                spoken_summary="Call utha raha hoon.",
                priority=1,
                scheduling_decision="PREEMPT_CURRENT",
                scheduling_reason="Incoming phone call answered; pauses active media"
            )

        if any(w in clean for w in ["call kaato", "phone kaato", "reject call", "decline call", "cut phone", "phone cut", "drop call"]):
            return FastPathMatch(
                matched=True,
                intent="telephony_reject",
                tool_name="telephony_reject_call",
                action="reject",
                confidence=0.99,
                spoken_summary="Call decline kar di gayi hai.",
                priority=1,
                scheduling_decision="PREEMPT_CURRENT",
                scheduling_reason="Call declined immediately"
            )

        # 8. WHATSAPP MCP (Read Messages)
        if any(w in clean for w in ["whatsapp padho", "read whatsapp", "whatsapp message padho", "kiska whatsapp aaya", "whatsapp check karo"]):
            return FastPathMatch(
                matched=True,
                intent="whatsapp_read",
                tool_name="whatsapp_read_messages",
                action="read",
                confidence=0.98,
                spoken_summary="Checking unread WhatsApp messages.",
                priority=2,
                scheduling_decision="EXECUTE_IMMEDIATELY",
                scheduling_reason="User requested WhatsApp message readout"
            )

        # 9. SMS MCP (Read Text Messages)
        if any(w in clean for w in ["sms padho", "read sms", "message padho", "unread sms", "sms check karo", "text message"]):
            return FastPathMatch(
                matched=True,
                intent="sms_read",
                tool_name="sms_read_messages",
                action="read",
                confidence=0.98,
                spoken_summary="Checking unread SMS messages.",
                priority=2,
                scheduling_decision="EXECUTE_IMMEDIATELY",
                scheduling_reason="User requested SMS readout"
            )

        # 10. EMAIL MCP (Read Unread Emails)
        if any(w in clean for w in ["email check karo", "read email", "unread mail padho", "mails check karo", "mail padho", "check inbox"]):
            return FastPathMatch(
                matched=True,
                intent="email_read",
                tool_name="email_read_unread",
                action="read",
                confidence=0.98,
                spoken_summary="Checking unread emails in inbox.",
                priority=2,
                scheduling_decision="EXECUTE_IMMEDIATELY",
                scheduling_reason="User requested email summary"
            )

        return None


class SentencePipeliner:
    """
    Sentence splitter for ultra-low latency voice pipelining (Voice-Core pattern).
    Splits incoming text tokens at sentence boundaries so TTS synthesis begins instantly.
    """

    SENTENCE_END_REGEX = re.compile(r'([.?!;:\n]+)\s*')

    @classmethod
    def split_sentences(cls, text: str) -> List[str]:
        raw_parts = cls.SENTENCE_END_REGEX.split(text)
        sentences: List[str] = []
        for i in range(0, len(raw_parts), 2):
            part = raw_parts[i]
            punct = raw_parts[i + 1] if i + 1 < len(raw_parts) else ""
            full = (part + punct).strip()
            if full:
                sentences.append(full)
        return sentences if sentences else [text]
