import pytest
from backend.app.services.indic_tts_service import indic_tts_engine, IndicNaturalTuner


@pytest.mark.asyncio
async def test_indic_tts_cleaner():
    raw = '<break time="500ms"/> Namaste! Spotify pe lofi song play karo <prosody pitch="+0Hz"/>'
    cleaned = IndicNaturalTuner.clean_and_prepare(raw)
    assert "<break" not in cleaned
    assert "<prosody" not in cleaned
    assert "स्पॉटिफ़ाई" in cleaned
    assert "लो-फ़ाई" in cleaned


@pytest.mark.asyncio
async def test_indic_tts_synthesize_hindi():
    audio = await indic_tts_engine.synthesize_speech(
        text="नमस्ते! मैं आसिस हूँ।",
        lang="hi",
        gender="female"
    )
    assert isinstance(audio, bytes)
    assert len(audio) > 1000  # Valid MP3 audio bytes


@pytest.mark.asyncio
async def test_indic_tts_synthesize_english():
    audio = await indic_tts_engine.synthesize_speech(
        text="Hello! I am your ASIS assistant.",
        lang="en",
        gender="female"
    )
    assert isinstance(audio, bytes)
    assert len(audio) > 1000


@pytest.mark.asyncio
async def test_tts_http_endpoint(client):
    resp = await client.post("/api/v1/assistant/tts", json={
        "text": "नमस्ते! सब कुछ तैयार है।",
        "language": "hi",
        "gender": "female"
    })
    assert resp.status_code == 200
    assert resp.headers["content-type"] == "audio/mpeg"
    assert len(resp.content) > 1000


@pytest.mark.asyncio
async def test_tts_live_pitch_and_tuning_lock(client):
    # 1. Fetch current tuning
    get_resp = await client.get("/api/v1/assistant/tts/tuning")
    assert get_resp.status_code == 200
    data = get_resp.json()
    assert "locked_pitch" in data
    assert "locked_rate" in data

    # 2. Lock custom pitch & rate from manual slider
    lock_resp = await client.post("/api/v1/assistant/tts/tuning", json={
        "pitch": "-2Hz",
        "rate": "-4%",
        "voice": "hi-IN-SwaraNeural"
    })
    assert lock_resp.status_code == 200
    lock_data = lock_resp.json()
    assert lock_data["status"] == "locked"
    assert lock_data["profile"]["locked_pitch"] == "-2Hz"
    assert lock_data["profile"]["locked_rate"] == "-4%"

    # 3. Test synthesis with custom live scrolling pitch
    live_resp = await client.post("/api/v1/assistant/tts", json={
        "text": "Hello World",
        "pitch": "+3Hz",
        "rate": "-1%"
    })
    assert live_resp.status_code == 200
    assert len(live_resp.content) > 500
