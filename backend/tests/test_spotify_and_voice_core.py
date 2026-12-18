import pytest
from backend.app.services.voice_core_engine import VoiceCoreEngine, VoiceCoreNormalizer, SentencePipeliner
from backend.app.services.spotify_mcp_service import spotify_service


def test_voice_core_normalizer():
    raw = "Hey ASIS please play Arijit Singh on spotify karo"
    cleaned = VoiceCoreNormalizer.fold_and_clean(raw)
    assert "play arijit singh on spotify" in cleaned
    assert "hey" not in cleaned
    assert "please" not in cleaned


def test_voice_core_fast_path_spotify_play():
    query = "Play Tum Hi Ho on Spotify"
    match = VoiceCoreEngine.evaluate_fast_path(query)
    assert match is not None
    assert match.matched is True
    assert match.intent == "spotify_play"
    assert match.tool_name == "spotify_play"
    assert "tum hi ho" in match.parameters["query"].lower()


def test_voice_core_fast_path_spotify_controls():
    pause_match = VoiceCoreEngine.evaluate_fast_path("gaana roko")
    assert pause_match is not None
    assert pause_match.tool_name == "spotify_pause"

    vol_match = VoiceCoreEngine.evaluate_fast_path("set volume to 75")
    assert vol_match is not None
    assert vol_match.tool_name == "spotify_set_volume"
    assert vol_match.parameters["volume_percent"] == 75


def test_sentence_pipeliner():
    text = "Playing your music now. Hope you enjoy the track! Let me know if you need anything else."
    sentences = SentencePipeliner.split_sentences(text)
    assert len(sentences) >= 2
    assert "Playing your music now." in sentences[0]


@pytest.mark.asyncio
async def test_assistant_api_spotify_integration(client):
    response = await client.post("/api/v1/assistant/command", json={
        "query": "Play Kesariya on Spotify",
        "device_id": "test_device_001"
    })
    assert response.status_code == 200
    data = response.json()
    assert data["execution_mode"] == "direct_action"
    assert "spotify" in data["direct_action"]["tool_name"]
    assert "kesariya" in data["direct_action"]["parameters"]["query"].lower()


@pytest.mark.asyncio
async def test_indic_tts_demo_endpoint(client):
    response = await client.get("/api/v1/assistant/tts/demo")
    assert response.status_code == 200
    assert response.headers["content-type"] == "audio/mpeg"
    assert len(response.content) > 1000
