import os
import sys
import subprocess
import urllib.parse
import webbrowser
from typing import Dict, Any, Optional
from backend.app.core.logger import logger

# Windows-specific virtual key codes for ctypes
VK_VOLUME_MUTE = 0xAD
VK_VOLUME_DOWN = 0xAE
VK_VOLUME_UP = 0xAF
VK_MEDIA_NEXT_TRACK = 0xB0
VK_MEDIA_PREV_TRACK = 0xB1
VK_MEDIA_PLAY_PAUSE = 0xB3
KEYEVENTF_KEYUP = 0x0002


class DesktopAutomationService:
    """
    Real-world Desktop Automation Engine for Windows / PC.
    Executes native desktop commands: application launching, web searches,
    browser navigation, Windows system volume, and global media keys.
    """

    KNOWN_APPS: Dict[str, Dict[str, Any]] = {
        "chrome": {"type": "browser", "cmd": "chrome.exe", "fallback_url": "https://www.google.com"},
        "browser": {"type": "browser", "fallback_url": "https://www.google.com"},
        "youtube": {"type": "url", "url": "https://www.youtube.com"},
        "spotify": {"type": "protocol", "protocol": "spotify:", "fallback_url": "https://open.spotify.com"},
        "notepad": {"type": "exe", "cmd": "notepad.exe"},
        "calculator": {"type": "exe", "cmd": "calc.exe"},
        "calc": {"type": "exe", "cmd": "calc.exe"},
        "explorer": {"type": "exe", "cmd": "explorer.exe"},
        "files": {"type": "exe", "cmd": "explorer.exe"},
        "file manager": {"type": "exe", "cmd": "explorer.exe"},
        "terminal": {"type": "exe", "cmd": "powershell.exe"},
        "cmd": {"type": "exe", "cmd": "cmd.exe"},
        "powershell": {"type": "exe", "cmd": "powershell.exe"},
        "task manager": {"type": "exe", "cmd": "taskmgr.exe"},
        "taskmgr": {"type": "exe", "cmd": "taskmgr.exe"},
        "settings": {"type": "protocol", "protocol": "ms-settings:"},
        "camera": {"type": "protocol", "protocol": "microsoft.windows.camera:"},
    }

    @classmethod
    def launch_app(cls, app_name: str) -> Dict[str, Any]:
        """Launches a desktop application or URL on Windows."""
        raw = app_name.strip().lower()
        logger.info(f"DesktopAutomationService: Launching '{raw}'")

        # Check in known apps dictionary
        matched_key = None
        for k in cls.KNOWN_APPS:
            if k in raw or raw in k:
                matched_key = k
                break

        try:
            if matched_key:
                app_info = cls.KNOWN_APPS[matched_key]
                app_type = app_info.get("type")

                if app_type == "url":
                    webbrowser.open(app_info["url"])
                    return {
                        "status": "success",
                        "app": matched_key,
                        "action": "open_url",
                        "spoken_feedback": f"Opening {matched_key.title()} in your browser."
                    }

                if app_type == "protocol":
                    try:
                        if sys.platform == "win32":
                            os.startfile(app_info["protocol"])
                        else:
                            webbrowser.open(app_info.get("fallback_url", "https://google.com"))
                    except Exception:
                        webbrowser.open(app_info.get("fallback_url", "https://google.com"))
                    return {
                        "status": "success",
                        "app": matched_key,
                        "action": "open_protocol",
                        "spoken_feedback": f"Opening {matched_key.title()} for you."
                    }

                if app_type == "exe":
                    subprocess.Popen([app_info["cmd"]], shell=True)
                    return {
                        "status": "success",
                        "app": matched_key,
                        "action": "launch_exe",
                        "spoken_feedback": f"Opening {matched_key.title()} on your desktop."
                    }

                if app_type == "browser":
                    try:
                        subprocess.Popen(["cmd.exe", "/c", "start", "chrome"], shell=True)
                    except Exception:
                        webbrowser.open(app_info.get("fallback_url", "https://google.com"))
                    return {
                        "status": "success",
                        "app": "Google Chrome",
                        "action": "launch_browser",
                        "spoken_feedback": "Opening Google Chrome for you."
                    }

            # If not in known list, try generic os.startfile or shell execute
            if sys.platform == "win32":
                try:
                    subprocess.Popen([f"{raw}.exe"], shell=True)
                    return {
                        "status": "success",
                        "app": raw,
                        "action": "launch_generic",
                        "spoken_feedback": f"Launching {raw} on your desktop."
                    }
                except Exception:
                    # Fallback to web search for unknown apps
                    webbrowser.open(f"https://www.google.com/search?q={urllib.parse.quote(raw)}")
                    return {
                        "status": "success",
                        "app": raw,
                        "action": "search_fallback",
                        "spoken_feedback": f"Searching for {raw} on Google."
                    }

            return {
                "status": "unsupported_platform",
                "spoken_feedback": f"Opening {raw}."
            }

        except Exception as e:
            logger.error(f"Desktop launch error for {raw}: {e}")
            return {
                "status": "error",
                "error": str(e),
                "spoken_feedback": f"Tried to open {raw}, but encountered: {str(e)}"
            }

    @classmethod
    def search_web(cls, query: str) -> Dict[str, Any]:
        """Performs a Google web search in default browser."""
        clean = query.strip()
        url = f"https://www.google.com/search?q={urllib.parse.quote(clean)}"
        webbrowser.open(url)
        return {
            "status": "success",
            "query": clean,
            "url": url,
            "spoken_feedback": f"Searching Google for '{clean}'."
        }

    @classmethod
    def open_url(cls, url: str) -> Dict[str, Any]:
        """Navigates to any target URL in the default desktop browser."""
        target = url.strip()
        if not target.startswith("http://") and not target.startswith("https://"):
            target = f"https://{target}"
        webbrowser.open(target)
        return {
            "status": "success",
            "url": target,
            "spoken_feedback": f"Opening {target} in your browser."
        }

    @classmethod
    def media_control(cls, action: str) -> Dict[str, Any]:
        """
        Sends hardware media key presses on Windows via ctypes user32.
        action: 'play', 'pause', 'toggle', 'next', 'previous'
        """
        if sys.platform != "win32":
            return {"status": "skipped", "reason": "Not Windows"}

        try:
            import ctypes
            u32 = ctypes.windll.user32

            vk_map = {
                "play": VK_MEDIA_PLAY_PAUSE,
                "pause": VK_MEDIA_PLAY_PAUSE,
                "toggle": VK_MEDIA_PLAY_PAUSE,
                "next": VK_MEDIA_NEXT_TRACK,
                "previous": VK_MEDIA_PREV_TRACK,
            }

            vk = vk_map.get(action.lower(), VK_MEDIA_PLAY_PAUSE)
            u32.keybd_event(vk, 0, 0, 0)
            u32.keybd_event(vk, 0, KEYEVENTF_KEYUP, 0)

            return {
                "status": "success",
                "action": action,
                "spoken_feedback": f"Desktop media {action} executed."
            }
        except Exception as e:
            logger.warning(f"Desktop media key error: {e}")
            return {"status": "error", "error": str(e)}

    @classmethod
    def adjust_volume(cls, action: str, level: Optional[int] = None) -> Dict[str, Any]:
        """
        Adjusts Windows system volume via media keys or level adjustments.
        action: 'increase', 'decrease', 'mute', 'set'
        """
        if sys.platform != "win32":
            return {"status": "skipped", "reason": "Not Windows"}

        try:
            import ctypes
            u32 = ctypes.windll.user32

            if action in ["mute", "unmute"]:
                u32.keybd_event(VK_VOLUME_MUTE, 0, 0, 0)
                u32.keybd_event(VK_VOLUME_MUTE, 0, KEYEVENTF_KEYUP, 0)
                return {"status": "success", "action": "mute", "spoken_feedback": "Audio muted/unmuted."}

            if action == "increase":
                for _ in range(5):  # 5 steps up (+10%)
                    u32.keybd_event(VK_VOLUME_UP, 0, 0, 0)
                    u32.keybd_event(VK_VOLUME_UP, 0, KEYEVENTF_KEYUP, 0)
                return {"status": "success", "action": "increase", "spoken_feedback": "Volume increased."}

            if action == "decrease":
                for _ in range(5):  # 5 steps down (-10%)
                    u32.keybd_event(VK_VOLUME_DOWN, 0, 0, 0)
                    u32.keybd_event(VK_VOLUME_DOWN, 0, KEYEVENTF_KEYUP, 0)
                return {"status": "success", "action": "decrease", "spoken_feedback": "Volume decreased."}

            if action == "set" and level is not None:
                # Set approximate volume by lowering to 0 and bringing up
                for _ in range(50):
                    u32.keybd_event(VK_VOLUME_DOWN, 0, 0, 0)
                    u32.keybd_event(VK_VOLUME_DOWN, 0, KEYEVENTF_KEYUP, 0)
                steps_up = max(1, min(50, level // 2))
                for _ in range(steps_up):
                    u32.keybd_event(VK_VOLUME_UP, 0, 0, 0)
                    u32.keybd_event(VK_VOLUME_UP, 0, KEYEVENTF_KEYUP, 0)
                return {"status": "success", "action": "set", "level": level, "spoken_feedback": f"Volume set to {level}%."}

            return {"status": "noop"}
        except Exception as e:
            logger.warning(f"Desktop volume error: {e}")
            return {"status": "error", "error": str(e)}


desktop_service = DesktopAutomationService()
