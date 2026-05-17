import asyncio
import logging
import os
import sys
from typing import Any

import httpx
from yt_dlp import YoutubeDL

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)]
)
logger = logging.getLogger("listenbrainz-plugin")

class ListenBrainzPlugin:
    def __init__(self, core_api_url: str, auth_token: str):
        self.core_api_url = core_api_url.rstrip("/")
        self.auth_token = auth_token
        self.lb_base_url = "https://api.listenbrainz.org/1"
        self.mb_base_url = "https://musicbrainz.org/ws/2"
        self.user_agent = "MusicPipeline-ListenBrainzPlugin/1.0.0 ( contact@musicpipeline.io )"
        self.client = httpx.AsyncClient(headers={"User-Agent": self.user_agent})

        self.ydl_opts = {
            "quiet": True,
            "no_warnings": True,
            "extract_flat": True,
            "skip_download": True,
            "noplaylist": True,
        }

    async def close(self):
        await self.client.aclose()

    async def register_self(self):
        """Register the plugin in Core API."""
        url = f"{self.core_api_url}/plugins/register"
        payload = {
            "plugin": {
                "name": "listenbrainz",
                "version": "1.0.0",
                "description": "Import recording recommendations from ListenBrainz",
            }
        }
        try:
            response = await self.client.post(url, json=payload)
            response.raise_for_status()
            logger.info("Plugin successfully registered in Core API")
        except Exception as exc:
            logger.error(f"Plugin registration failed: {exc}")

    async def get_recommendations(self, username: str, count: int = 10) -> list[str]:
        """Fetch recording MBIDs from ListenBrainz."""
        url = f"{self.lb_base_url}/cf/recommendation/user/{username}/recording"
        params = {"count": count}

        try:
            response = await self.client.get(url, params=params)
            if response.status_code == 204:
                logger.info(f"No recommendations available for user {username}")
                return []
            response.raise_for_status()
            data = response.json()
            return [item["recording_mbid"] for item in data.get("payload", {}).get("mbids", [])]
        except Exception as exc:
            logger.error(f"Failed to fetch recommendations from ListenBrainz: {exc}")
            return []

    async def get_recording_details(self, mbid: str) -> dict[str, Any] | None:
        """Fetch recording details from MusicBrainz."""
        url = f"{self.mb_base_url}/recording/{mbid}"
        params = {"inc": "artist-credits+releases", "fmt": "json"}

        try:
            response = await self.client.get(url, params=params)
            response.raise_for_status()
            data = response.json()

            title = data.get("title")
            artist = data.get("artist-credit", [{}])[0].get("name")

            album = None
            releases = data.get("releases", [])
            for release in releases:
                if release.get("status") == "Official":
                    album = release.get("title")
                    break
            if not album and releases:
                album = releases[0].get("title")

            return {"title": title, "artist": artist, "album": album, "mbid": mbid}
        except Exception as exc:
            logger.warning(f"Failed to fetch MusicBrainz details for {mbid}: {exc}")
            return None

    def search_youtube(self, artist: str, title: str) -> str | None:
        """Search for a track on YouTube and return the URL."""
        query = f"ytsearch1:{artist} - {title}"
        try:
            with YoutubeDL(self.ydl_opts) as ydl:
                info = ydl.extract_info(query, download=False)
                if info and "entries" in info and info["entries"]:
                    return info["entries"][0].get("webpage_url")
        except Exception as exc:
            logger.error(f"YouTube search failed for {artist} - {title}: {exc}")
        return None

    async def create_import_job(self, user_id: str, youtube_url: str, metadata: dict[str, Any]):
        """Submit an import job to Core API."""
        url = f"{self.core_api_url}/import/youtube"
        payload = {
            "user_id": user_id,
            "url": youtube_url,
            "metadata": metadata
        }
        headers = {"Authorization": f"Bearer {self.auth_token}"}

        try:
            response = await self.client.post(url, json=payload, headers=headers)
            response.raise_for_status()
            logger.info(f"Successfully created job for {metadata.get('title')} ({youtube_url})")
            return response.json()
        except Exception as exc:
            logger.error(f"Failed to create job in Core API: {exc}")
            return None

    async def run(self, lb_username: str, user_id: str, count: int = 10):
        """Orchestrate the recommendation import process."""
        logger.info(f"Starting import for ListenBrainz user '{lb_username}' into system user '{user_id}'")

        await self.register_self()

        mbids = await self.get_recommendations(lb_username, count)
        if not mbids:
            return

        for i, mbid in enumerate(mbids):
            if i > 0:
                await asyncio.sleep(1) # MusicBrainz rate limit

            details = await self.get_recording_details(mbid)
            if not details:
                continue

            youtube_url = self.search_youtube(details["artist"], details["title"])
            if not youtube_url:
                continue

            metadata = {
                "title": details["title"],
                "artist": details["artist"],
                "album": details["album"],
                "mbid": mbid,
                "source": "listenbrainz_plugin"
            }

            await self.create_import_job(user_id, youtube_url, metadata)

async def main():
    core_api_url = os.getenv("CORE_API_URL", "http://localhost:8000")
    auth_token = os.getenv("AUTH_TOKEN")
    lb_username = os.getenv("LB_USERNAME")
    user_id = os.getenv("USER_ID")
    count = int(os.getenv("COUNT", "10"))

    if not all([auth_token, lb_username, user_id]):
        logger.error("Missing required environment variables: AUTH_TOKEN, LB_USERNAME, USER_ID")
        sys.exit(1)

    plugin = ListenBrainzPlugin(core_api_url, auth_token)
    try:
        await plugin.run(lb_username, user_id, count)
    finally:
        await plugin.close()

if __name__ == "__main__":
    asyncio.run(main())
