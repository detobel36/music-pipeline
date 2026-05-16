"""YouTube metadata provider - uses already-extracted yt-dlp info."""
from __future__ import annotations

import logging
from typing import Any

from . import MetadataProvider, ProviderResult


class YouTubeProvider(MetadataProvider):
    """Extract metadata from yt-dlp info dictionary."""

    @property
    def provider_name(self) -> str:
        return "youtube"

    def search(
        self,
        query: str,
        artist_hint: str | None = None,
        duration_sec: int | None = None,
    ) -> list[ProviderResult]:
        """YouTube provider doesn't search - use extract_from_info instead."""
        self.logger.warning(
            "search() called on YouTube provider - use extract_from_info() instead"
        )
        return []

    def extract_from_info(self, info: dict[str, Any]) -> ProviderResult:
        """Extract metadata from yt-dlp info dictionary.
        
        Args:
            info: yt-dlp extract_info result dictionary
            
        Returns:
            ProviderResult with extracted metadata
        """
        title = info.get("title", "Unknown")
        uploader = info.get("uploader", "Unknown Artist")
        duration = info.get("duration", None)  # in seconds
        
        return ProviderResult(
            provider_name=self.provider_name,
            title=title,
            artists=[uploader] if uploader else [],
            album="",  # YouTube doesn't provide album info
            duration_sec=duration,
            raw_data={
                "video_id": info.get("id"),
                "url": info.get("webpage_url"),
                "upload_date": info.get("upload_date"),
                "description": info.get("description", ""),
            },
        )
