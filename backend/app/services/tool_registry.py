from typing import Dict, Any, List, Optional
from pydantic import BaseModel


class ToolParameter(BaseModel):
    name: str
    type: str
    description: str
    required: bool = True
    default: Optional[Any] = None


class ToolDefinition(BaseModel):
    name: str
    version: str
    description: str
    required_permissions: List[str]
    parameters: List[ToolParameter]
    timeout_seconds: int = 10
    requires_user_confirmation: bool = False
    verification_method: str = "state_inspection"


# Allowlisted Android & MCP Tools Registry
ANDROID_ALLOWLISTED_TOOLS: Dict[str, ToolDefinition] = {
    # --- Native Android Tools ---
    "app_launcher": ToolDefinition(
        name="app_launcher",
        version="1.0.0",
        description="Opens an installed Android application by package name or common app alias",
        required_permissions=[],
        parameters=[
            ToolParameter(name="package_name", type="string", description="e.g. com.spotify.music", required=False),
            ToolParameter(name="app_name", type="string", description="Common name e.g. maps, spotify, youtube", required=True)
        ],
        verification_method="foreground_package_check"
    ),
    "media_control": ToolDefinition(
        name="media_control",
        version="1.0.0",
        description="Controls media playback (play, pause, next, previous, toggle)",
        required_permissions=[],
        parameters=[
            ToolParameter(name="action", type="string", description="play, pause, next, previous, toggle", required=True)
        ],
        verification_method="media_session_state"
    ),
    "system_settings": ToolDefinition(
        name="system_settings",
        version="1.0.0",
        description="Adjusts supported system settings (volume, brightness, wifi, bluetooth)",
        required_permissions=["WRITE_SETTINGS"],
        parameters=[
            ToolParameter(name="setting", type="string", description="volume, brightness, wifi, bluetooth", required=True),
            ToolParameter(name="action", type="string", description="set, toggle, increase, decrease", required=True),
            ToolParameter(name="value", type="string", description="Target value or level", required=False)
        ],
        verification_method="settings_readback"
    ),
    "navigation": ToolDefinition(
        name="navigation",
        version="1.0.0",
        description="Launches turn-by-turn navigation to a specified destination",
        required_permissions=["ACCESS_FINE_LOCATION"],
        parameters=[
            ToolParameter(name="destination", type="string", description="Target destination address or landmark", required=True),
            ToolParameter(name="mode", type="string", description="driving, walking, bicycling", required=False, default="driving")
        ],
        verification_method="intent_dispatched"
    ),
    "messaging": ToolDefinition(
        name="messaging",
        version="1.0.0",
        description="Drafts or sends an SMS or WhatsApp message",
        required_permissions=["SEND_SMS"],
        requires_user_confirmation=True,
        parameters=[
            ToolParameter(name="recipient", type="string", description="Contact name or phone number", required=True),
            ToolParameter(name="message", type="string", description="Content of the message", required=True),
            ToolParameter(name="app", type="string", description="sms or whatsapp", required=False, default="sms")
        ],
        verification_method="message_dispatch_verification"
    ),
    "telephony": ToolDefinition(
        name="telephony",
        version="1.0.0",
        description="Initiates a phone call to a contact or phone number",
        required_permissions=["CALL_PHONE"],
        requires_user_confirmation=True,
        parameters=[
            ToolParameter(name="contact_name_or_number", type="string", description="Target contact or phone number", required=True)
        ],
        verification_method="call_state_listener"
    ),
    "ui_automation": ToolDefinition(
        name="ui_automation",
        version="1.0.0",
        description="Inspects active screen via accessibility tree and performs click or scroll",
        required_permissions=["BIND_ACCESSIBILITY_SERVICE"],
        parameters=[
            ToolParameter(name="target_label", type="string", description="Semantic text or contentDescription", required=True),
            ToolParameter(name="action", type="string", description="click, type_text, scroll_forward", required=True),
            ToolParameter(name="input_text", type="string", description="Text to type if action is type_text", required=False)
        ],
        verification_method="accessibility_node_state"
    ),
    "system_clock": ToolDefinition(
        name="system_clock",
        version="1.0.0",
        description="Gets device current time or date",
        required_permissions=[],
        parameters=[
            ToolParameter(name="action", type="string", description="get_time, get_date", required=True)
        ],
        verification_method="instant_read"
    ),

    # --- Spotify MCP Server Tools (from github.com/marcelmarais/spotify-mcp-server) ---
    "spotify_play": ToolDefinition(
        name="spotify_play",
        version="1.0.0",
        description="Plays a track, artist, album, playlist, or search query on Spotify",
        required_permissions=[],
        parameters=[
            ToolParameter(name="query", type="string", description="Search query or track/artist name", required=False),
            ToolParameter(name="uri", type="string", description="Spotify URI (e.g. spotify:track:xxx)", required=False),
            ToolParameter(name="type", type="string", description="track, artist, album, playlist", required=False, default="track")
        ],
        verification_method="spotify_playback_readback"
    ),
    "spotify_pause": ToolDefinition(
        name="spotify_pause",
        version="1.0.0",
        description="Pauses playback on the active Spotify player",
        required_permissions=[],
        parameters=[],
        verification_method="spotify_playback_readback"
    ),
    "spotify_next": ToolDefinition(
        name="spotify_next",
        version="1.0.0",
        description="Skips to the next track on Spotify",
        required_permissions=[],
        parameters=[],
        verification_method="spotify_playback_readback"
    ),
    "spotify_previous": ToolDefinition(
        name="spotify_previous",
        version="1.0.0",
        description="Skips to the previous track on Spotify",
        required_permissions=[],
        parameters=[],
        verification_method="spotify_playback_readback"
    ),
    "spotify_set_volume": ToolDefinition(
        name="spotify_set_volume",
        version="1.0.0",
        description="Sets the Spotify volume percentage (0-100)",
        required_permissions=[],
        parameters=[
            ToolParameter(name="volume_percent", type="integer", description="Target volume 0 to 100", required=True)
        ],
        verification_method="spotify_playback_readback"
    ),
    "spotify_get_now_playing": ToolDefinition(
        name="spotify_get_now_playing",
        version="1.0.0",
        description="Retrieves information about the currently playing track on Spotify",
        required_permissions=[],
        parameters=[],
        verification_method="spotify_playback_readback"
    ),
    "spotify_search": ToolDefinition(
        name="spotify_search",
        version="1.0.0",
        description="Searches Spotify for tracks, artists, albums, or playlists",
        required_permissions=[],
        parameters=[
            ToolParameter(name="query", type="string", description="Search term", required=True),
            ToolParameter(name="type", type="string", description="track, artist, album, playlist", required=False, default="track"),
            ToolParameter(name="limit", type="integer", description="Max results to return", required=False, default=5)
        ],
        verification_method="spotify_playback_readback"
    ),

    # --- Phone Controller & Telephony MCP Tools ---
    "telephony_answer_call": ToolDefinition(
        name="telephony_answer_call",
        version="1.0.0",
        description="Answers the incoming phone call with hands-free car audio",
        required_permissions=["ANSWER_PHONE_CALLS"],
        parameters=[],
        verification_method="call_state_listener"
    ),
    "telephony_reject_call": ToolDefinition(
        name="telephony_reject_call",
        version="1.0.0",
        description="Rejects or declines the incoming phone call with optional SMS reason",
        required_permissions=["ANSWER_PHONE_CALLS"],
        parameters=[
            ToolParameter(name="send_sms_reason", type="string", description="Optional quick SMS reply", required=False)
        ],
        verification_method="call_state_listener"
    ),
    "telephony_get_call_status": ToolDefinition(
        name="telephony_get_call_status",
        version="1.0.0",
        description="Checks the current phone call state (ringing, active, idle)",
        required_permissions=["READ_PHONE_STATE"],
        parameters=[],
        verification_method="instant_read"
    ),
    "telephony_make_call": ToolDefinition(
        name="telephony_make_call",
        version="1.0.0",
        description="Dials an outgoing phone call",
        required_permissions=["CALL_PHONE"],
        parameters=[
            ToolParameter(name="contact_name_or_number", type="string", description="Target contact or number", required=True)
        ],
        verification_method="call_state_listener"
    ),

    # --- WhatsApp MCP Tools ---
    "whatsapp_read_messages": ToolDefinition(
        name="whatsapp_read_messages",
        version="1.0.0",
        description="Reads unread WhatsApp messages received on device",
        required_permissions=["BIND_NOTIFICATION_LISTENER_SERVICE"],
        parameters=[
            ToolParameter(name="limit", type="integer", description="Max messages to read", required=False, default=3)
        ],
        verification_method="instant_read"
    ),
    "whatsapp_send_message": ToolDefinition(
        name="whatsapp_send_message",
        version="1.0.0",
        description="Sends a WhatsApp message to a recipient",
        required_permissions=["BIND_ACCESSIBILITY_SERVICE"],
        parameters=[
            ToolParameter(name="recipient", type="string", description="Contact name or phone number", required=True),
            ToolParameter(name="message", type="string", description="Message content", required=True)
        ],
        verification_method="message_dispatch_verification"
    ),

    # --- SMS MCP Tools ---
    "sms_read_messages": ToolDefinition(
        name="sms_read_messages",
        version="1.0.0",
        description="Reads unread SMS text messages received on device",
        required_permissions=["READ_SMS"],
        parameters=[
            ToolParameter(name="limit", type="integer", description="Max SMS to read", required=False, default=3)
        ],
        verification_method="instant_read"
    ),
    "sms_send_message": ToolDefinition(
        name="sms_send_message",
        version="1.0.0",
        description="Sends an SMS text message to a recipient",
        required_permissions=["SEND_SMS"],
        parameters=[
            ToolParameter(name="recipient", type="string", description="Contact name or number", required=True),
            ToolParameter(name="message", type="string", description="SMS text content", required=True)
        ],
        verification_method="message_dispatch_verification"
    ),

    # --- Email MCP Tools ---
    "email_read_unread": ToolDefinition(
        name="email_read_unread",
        version="1.0.0",
        description="Reads unread email messages from inbox",
        required_permissions=[],
        parameters=[
            ToolParameter(name="limit", type="integer", description="Max emails to summarize", required=False, default=3)
        ],
        verification_method="instant_read"
    ),
    "email_send": ToolDefinition(
        name="email_send",
        version="1.0.0",
        description="Drafts and sends an email via MCP server",
        required_permissions=[],
        parameters=[
            ToolParameter(name="recipient", type="string", description="Email address", required=True),
            ToolParameter(name="subject", type="string", description="Email subject", required=True),
            ToolParameter(name="body", type="string", description="Email body content", required=True)
        ],
        verification_method="instant_read"
    ),

    # --- Desktop Automation Tools ---
    "desktop_launch": ToolDefinition(
        name="desktop_launch",
        version="1.0.0",
        description="Launches desktop applications on PC (chrome, notepad, calculator, explorer, spotify)",
        required_permissions=[],
        parameters=[
            ToolParameter(name="app_name", type="string", description="Name of application to launch", required=True)
        ],
        verification_method="process_check"
    ),
    "desktop_web_search": ToolDefinition(
        name="desktop_web_search",
        version="1.0.0",
        description="Performs a Google web search in desktop browser",
        required_permissions=[],
        parameters=[
            ToolParameter(name="query", type="string", description="Search query string", required=True)
        ],
        verification_method="browser_nav"
    ),
    "desktop_open_url": ToolDefinition(
        name="desktop_open_url",
        version="1.0.0",
        description="Navigates to a specific website URL in desktop browser",
        required_permissions=[],
        parameters=[
            ToolParameter(name="url", type="string", description="URL to open", required=True)
        ],
        verification_method="browser_nav"
    ),
    "desktop_volume": ToolDefinition(
        name="desktop_volume",
        version="1.0.0",
        description="Controls desktop system volume (increase, decrease, mute, set)",
        required_permissions=[],
        parameters=[
            ToolParameter(name="action", type="string", description="increase, decrease, mute, set", required=True),
            ToolParameter(name="level", type="integer", description="Volume percentage 0-100", required=False)
        ],
        verification_method="instant_read"
    ),
    "desktop_media": ToolDefinition(
        name="desktop_media",
        version="1.0.0",
        description="Controls desktop media playback (play, pause, next, previous)",
        required_permissions=[],
        parameters=[
            ToolParameter(name="action", type="string", description="play, pause, toggle, next, previous", required=True)
        ],
        verification_method="instant_read"
    ),
}


def get_tool_definition(tool_name: str) -> Optional[ToolDefinition]:
    return ANDROID_ALLOWLISTED_TOOLS.get(tool_name)


def is_tool_allowed(tool_name: str) -> bool:
    return tool_name in ANDROID_ALLOWLISTED_TOOLS
