import pytest
from backend.app.services.desktop_service import DesktopAutomationService, desktop_service
from backend.app.services.gemini_provider import GeminiProvider


def test_desktop_service_known_apps():
    # Notepad test
    res_notepad = desktop_service.launch_app("notepad")
    assert res_notepad["status"] == "success"
    assert res_notepad["app"] == "notepad"
    assert "Notepad" in res_notepad["spoken_feedback"]

    # Calculator test
    res_calc = desktop_service.launch_app("calculator")
    assert res_calc["status"] == "success"
    assert res_calc["app"] == "calculator"

    # YouTube URL test
    res_yt = desktop_service.launch_app("youtube")
    assert res_yt["status"] == "success"
    assert "youtube" in res_yt["spoken_feedback"].lower()


def test_desktop_service_media_and_volume():
    # Volume control
    res_vol_up = desktop_service.adjust_volume("increase")
    assert res_vol_up["status"] in ["success", "skipped"]

    res_mute = desktop_service.adjust_volume("mute")
    assert res_mute["status"] in ["success", "skipped"]

    # Media control
    res_media = desktop_service.media_control("toggle")
    assert res_media["status"] in ["success", "skipped"]


@pytest.mark.asyncio
async def test_gemini_provider_effective_key_and_model():
    provider = GeminiProvider(api_key="test_sample_key", model="gemini-2.5-flash")
    assert provider.effective_api_key == "test_sample_key"
    assert provider.effective_model == "gemini-2.5-flash"
    assert provider.get_status()["configured"] is True
