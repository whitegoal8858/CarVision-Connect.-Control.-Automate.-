import os
import json
from typing import Dict, Any, List, Optional
import httpx
from backend.app.core.config import settings
from backend.app.core.logger import logger


class SpotifyMCPService:
    """
    Spotify MCP Server Client & Execution Bridge.
    Implements the tool schema and execution model from https://github.com/marcelmarais/spotify-mcp-server.
    Supports both direct Spotify Web API execution (with auto-refreshing tokens)
    and graceful delegation to the Android Spotify Native Intent.
    """

    SPOTIFY_API_BASE = "https://api.spotify.com/v1"
    SPOTIFY_TOKEN_URL = "https://accounts.spotify.com/api/token"

    def __init__(self):
        self.client_id = settings.SPOTIFY_CLIENT_ID or os.getenv("SPOTIFY_CLIENT_ID", "")
        self.client_secret = settings.SPOTIFY_CLIENT_SECRET or os.getenv("SPOTIFY_CLIENT_SECRET", "")
        self.refresh_token = settings.SPOTIFY_REFRESH_TOKEN or os.getenv("SPOTIFY_REFRESH_TOKEN", "")
        self.mcp_server_url = settings.SPOTIFY_MCP_SERVER_URL or "http://localhost:3000"
        self.access_token: Optional[str] = os.getenv("SPOTIFY_ACCESS_TOKEN", None)
        self._connected = False
        self._last_error: Optional[str] = None

    def configure(
        self,
        client_id: Optional[str] = None,
        client_secret: Optional[str] = None,
        refresh_token: Optional[str] = None,
        mcp_server_url: Optional[str] = None
    ):
        """Dynamically reconfigures Spotify MCP credentials at runtime."""
        if client_id is not None:
            self.client_id = client_id.strip()
            settings.SPOTIFY_CLIENT_ID = self.client_id
        if client_secret is not None:
            self.client_secret = client_secret.strip()
            settings.SPOTIFY_CLIENT_SECRET = self.client_secret
        if refresh_token is not None:
            self.refresh_token = refresh_token.strip()
            settings.SPOTIFY_REFRESH_TOKEN = self.refresh_token
        if mcp_server_url is not None:
            self.mcp_server_url = mcp_server_url.strip()
            settings.SPOTIFY_MCP_SERVER_URL = self.mcp_server_url
        self.access_token = None
        self._connected = False
        self._last_error = None
        logger.info("Spotify MCP Service configuration updated.")

    async def test_connection(self) -> Dict[str, Any]:
        """Tests connectivity to Spotify MCP Server and Spotify API."""
        mcp_live = False
        mcp_details = "Not reachable"
        # 1. Test MCP server HTTP endpoint if configured
        if self.mcp_server_url:
            try:
                async with httpx.AsyncClient(timeout=3.0) as client:
                    resp = await client.get(f"{self.mcp_server_url.rstrip('/')}/health")
                    if resp.status_code == 200:
                        mcp_live = True
                        mcp_details = "MCP Server active and responding"
            except Exception:
                pass

        # 2. Test Spotify OAuth / Access Token
        token = await self._ensure_access_token()
        if not token:
            is_configured = bool(self.client_id and self.client_secret)
            return {
                "connected": False,
                "mcp_server_live": mcp_live,
                "mcp_details": mcp_details,
                "api_authenticated": False,
                "client_id_configured": is_configured,
                "message": "Spotify credentials not configured or token refresh failed. Running in native intent fallback mode.",
                "devices": []
            }

        # 3. Fetch connected devices
        devices = await self.get_devices()
        self._connected = True
        return {
            "connected": True,
            "mcp_server_live": mcp_live,
            "mcp_details": mcp_details,
            "api_authenticated": True,
            "client_id_configured": True,
            "active_devices_count": len(devices),
            "devices": devices,
            "message": "Spotify MCP connected successfully!"
        }

    async def get_status(self) -> Dict[str, Any]:
        """Returns comprehensive status of Spotify MCP subsystem."""
        has_creds = bool(self.client_id and self.client_secret)
        return {
            "service": "spotify_mcp",
            "connected": self._connected,
            "has_credentials": has_creds,
            "client_id_masked": f"{self.client_id[:6]}...{self.client_id[-4:]}" if len(self.client_id) > 10 else ("Configured" if self.client_id else "Not set"),
            "mcp_server_url": self.mcp_server_url,
            "last_error": self._last_error,
            "fallback_mode": not has_creds
        }

    async def get_devices(self) -> List[Dict[str, Any]]:
        """Retrieves list of user's active Spotify Connect devices."""
        token = await self._ensure_access_token()
        if not token:
            return []
        try:
            headers = {"Authorization": f"Bearer {token}"}
            async with httpx.AsyncClient(timeout=5.0) as client:
                resp = await client.get(f"{self.SPOTIFY_API_BASE}/me/player/devices", headers=headers)
                if resp.status_code == 200:
                    data = resp.json()
                    return data.get("devices", [])
        except Exception as e:
            logger.warning(f"Failed to fetch Spotify devices: {e}")
        return []

    async def _ensure_access_token(self) -> Optional[str]:
        """Refreshes Spotify access token using refresh_token if configured."""
        if self.access_token:
            return self.access_token

        if not (self.client_id and self.client_secret and self.refresh_token):
            return None

        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                resp = await client.post(
                    self.SPOTIFY_TOKEN_URL,
                    data={
                        "grant_type": "refresh_token",
                        "refresh_token": self.refresh_token,
                        "client_id": self.client_id,
                        "client_secret": self.client_secret,
                    },
                    headers={"Content-Type": "application/x-www-form-urlencoded"}
                )
                if resp.status_code == 200:
                    data = resp.json()
                    self.access_token = data.get("access_token")
                    logger.info("Successfully refreshed Spotify API access token.")
                    return self.access_token
                else:
                    logger.warning(f"Spotify token refresh failed: {resp.text}")
                    return None
        except Exception as e:
            logger.error(f"Error refreshing Spotify token: {e}")
            return None

    async def search_spotify(self, query: str, item_type: str = "track", limit: int = 5) -> Dict[str, Any]:
        """Search Spotify for tracks, artists, albums, or playlists."""
        token = await self._ensure_access_token()
        if not token:
            # Fallback for offline / unauthenticated mode
            return {
                "source": "fallback",
                "query": query,
                "type": item_type,
                "results": [{"name": f"{query} on Spotify", "uri": f"spotify:search:{query}"}],
                "message": "Spotify credentials not set; generated intent for device."
            }

        headers = {"Authorization": f"Bearer {token}"}
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.get(
                f"{self.SPOTIFY_API_BASE}/search",
                params={"q": query, "type": item_type, "limit": limit},
                headers=headers
            )
            if resp.status_code == 200:
                return resp.json()
            return {"error": resp.text, "status_code": resp.status_code}

    async def play(
        self,
        uri: Optional[str] = None,
        query: Optional[str] = None,
        item_type: str = "track",
        device_id: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Play track, album, playlist or resume playback.
        Matches `playMusic` tool from spotify-mcp-server.
        """
        token = await self._ensure_access_token()
        if not token:
            target = query or uri or "music"
            return {
                "status": "delegated_to_device",
                "tool": "app_launcher",
                "action": "open_spotify_search",
                "parameters": {"query": target, "app_name": "spotify"},
                "spoken_feedback": f"Playing {target} on Spotify."
            }

        # If query given instead of URI, search for the best match first
        target_uri = uri
        if not target_uri and query:
            search_res = await self.search_spotify(query, item_type=item_type, limit=1)
            items = search_res.get(f"{item_type}s", {}).get("items", [])
            if items:
                target_uri = items[0].get("uri")

        headers = {"Authorization": f"Bearer {token}"}
        payload: Dict[str, Any] = {}
        if target_uri:
            if "track" in target_uri:
                payload["uris"] = [target_uri]
            else:
                payload["context_uri"] = target_uri

        params = {"device_id": device_id} if device_id else {}
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.put(
                f"{self.SPOTIFY_API_BASE}/me/player/play",
                json=payload if payload else None,
                params=params,
                headers=headers
            )
            if resp.status_code in [200, 204]:
                return {
                    "status": "success",
                    "action": "play",
                    "uri": target_uri,
                    "spoken_feedback": f"Playing on Spotify."
                }
            return {
                "status": "device_fallback_needed",
                "error": resp.text,
                "status_code": resp.status_code
            }

    async def pause(self) -> Dict[str, Any]:
        """Pauses playback on active Spotify device."""
        token = await self._ensure_access_token()
        if not token:
            return {"status": "delegated_to_device", "action": "pause"}

        headers = {"Authorization": f"Bearer {token}"}
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.put(f"{self.SPOTIFY_API_BASE}/me/player/pause", headers=headers)
            return {"status": "success" if resp.status_code in [200, 204] else "failed"}

    async def next_track(self) -> Dict[str, Any]:
        """Skips to next track."""
        token = await self._ensure_access_token()
        if not token:
            return {"status": "delegated_to_device", "action": "next"}

        headers = {"Authorization": f"Bearer {token}"}
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.post(f"{self.SPOTIFY_API_BASE}/me/player/next", headers=headers)
            return {"status": "success" if resp.status_code in [200, 204] else "failed"}

    async def previous_track(self) -> Dict[str, Any]:
        """Returns to previous track."""
        token = await self._ensure_access_token()
        if not token:
            return {"status": "delegated_to_device", "action": "previous"}

        headers = {"Authorization": f"Bearer {token}"}
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.post(f"{self.SPOTIFY_API_BASE}/me/player/previous", headers=headers)
            return {"status": "success" if resp.status_code in [200, 204] else "failed"}

    async def set_volume(self, volume_percent: int) -> Dict[str, Any]:
        """Sets playback volume 0 to 100."""
        token = await self._ensure_access_token()
        if not token:
            return {"status": "delegated_to_device", "action": "set_volume", "volume": volume_percent}

        headers = {"Authorization": f"Bearer {token}"}
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.put(
                f"{self.SPOTIFY_API_BASE}/me/player/volume",
                params={"volume_percent": max(0, min(100, volume_percent))},
                headers=headers
            )
            return {"status": "success" if resp.status_code in [200, 204] else "failed"}

    async def get_now_playing(self) -> Dict[str, Any]:
        """Retrieves currently playing track details."""
        token = await self._ensure_access_token()
        if not token:
            return {"status": "unknown", "message": "Spotify API token not configured."}

        headers = {"Authorization": f"Bearer {token}"}
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.get(f"{self.SPOTIFY_API_BASE}/me/player/currently-playing", headers=headers)
            if resp.status_code == 200 and resp.text:
                data = resp.json()
                item = data.get("item", {})
                return {
                    "is_playing": data.get("is_playing", False),
                    "track_name": item.get("name"),
                    "artist": ", ".join(a.get("name") for a in item.get("artists", [])),
                    "album": item.get("album", {}).get("name"),
                    "progress_ms": data.get("progress_ms"),
                    "duration_ms": item.get("duration_ms"),
                }
            return {"is_playing": False, "message": "Nothing playing currently."}


spotify_service = SpotifyMCPService()
