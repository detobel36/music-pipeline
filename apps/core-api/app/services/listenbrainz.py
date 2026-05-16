from __future__ import annotations

import logging
from typing import Any

import httpx
from fastapi import HTTPException, status


class ListenBrainzService:
    def __init__(self) -> None:
        self.logger = logging.getLogger("services.listenbrainz")
        self.lb_base_url = "https://api.listenbrainz.org/1"
        self.mb_base_url = "https://musicbrainz.org/ws/2"
        self.user_agent = "MusicPipeline/1.0.0 ( contact@musicpipeline.io )"

    async def get_recommendations(self, username: str, count: int = 10) -> list[str]:
        """Fetch recording MBIDs from ListenBrainz."""
        url = f"{self.lb_base_url}/cf/recommendation/user/{username}/recording"
        params = {"count": count}

        async with httpx.AsyncClient() as client:
            try:
                response = await client.get(url, params=params, headers={"User-Agent": self.user_agent})
                if response.status_code == 204:
                    self.logger.info(f"No recommendations available for user {username}")
                    return []
                response.raise_for_status()
                data = response.json()
                mbids = [item["recording_mbid"] for item in data.get("payload", {}).get("mbids", [])]
                return mbids
            except httpx.HTTPStatusError as exc:
                self.logger.error(f"ListenBrainz API error: {exc}")
                if exc.response.status_code == 404:
                    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found on ListenBrainz")
                raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail="ListenBrainz API failed")
            except Exception as exc:
                self.logger.error(f"Failed to fetch recommendations: {exc}")
                raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail="Failed to fetch recommendations from ListenBrainz")

    async def get_recording_details(self, mbid: str) -> dict[str, Any] | None:
        """Fetch recording details from MusicBrainz."""
        url = f"{self.mb_base_url}/recording/{mbid}"
        params = {"inc": "artist-credits+releases", "fmt": "json"}

        async with httpx.AsyncClient() as client:
            try:
                response = await client.get(url, params=params, headers={"User-Agent": self.user_agent})
                response.raise_for_status()
                data = response.json()

                title = data.get("title")
                artist = data.get("artist-credit", [{}])[0].get("name")

                # Get the first official album if possible
                album = None
                releases = data.get("releases", [])
                for release in releases:
                    if release.get("status") == "Official":
                        album = release.get("title")
                        break
                if not album and releases:
                    album = releases[0].get("title")

                return {
                    "title": title,
                    "artist": artist,
                    "album": album,
                    "mbid": mbid
                }
            except Exception as exc:
                self.logger.warning(f"Failed to fetch MusicBrainz details for {mbid}: {exc}")
                return None
