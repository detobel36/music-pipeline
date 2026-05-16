"""Album cover download and embedding."""
from __future__ import annotations

import logging
from pathlib import Path

import requests

from metadata.canonical import CanonicalMetadata


class CoverManager:
    """Download and embed album covers."""

    def __init__(self, timeout_sec: float = 10.0) -> None:
        self.logger = logging.getLogger("worker.tagging.cover")
        self.timeout_sec = timeout_sec

    def get_cover(self, metadata: CanonicalMetadata) -> bytes | None:
        """Download album cover from best available source.
        
        Priority:
        1. Deezer cover (highest quality)
        2. MusicBrainz cover
        3. YouTube thumbnail fallback
        
        Args:
            metadata: CanonicalMetadata with source information
            
        Returns:
            Binary cover data or None if not available
        """
        # Try cover_url from metadata (usually Deezer)
        if metadata.cover_url:
            return self._download_cover(metadata.cover_url, "metadata_url")

        # Try to extract from sources
        sources = metadata.sources or {}

        # Try Deezer
        deezer = sources.get("deezer", {})
        if "cover_url" in deezer:
            return self._download_cover(deezer["cover_url"], "deezer")

        # Try MusicBrainz
        musicbrainz = sources.get("musicbrainz", {})
        if "cover_url" in musicbrainz:
            return self._download_cover(musicbrainz["cover_url"], "musicbrainz")

        # Try YouTube thumbnail
        youtube = sources.get("youtube", {})
        if "raw_data" in youtube:
            raw_data = youtube["raw_data"]
            video_id = raw_data.get("video_id")
            if video_id:
                youtube_url = f"https://img.youtube.com/vi/{video_id}/maxresdefault.jpg"
                return self._download_cover(youtube_url, "youtube")

        self.logger.debug("no cover available from any source")
        return None

    def _download_cover(self, url: str, source: str) -> bytes | None:
        """Download cover from URL.
        
        Args:
            url: URL to download from
            source: Source name for logging
            
        Returns:
            Binary cover data or None if download failed
        """
        try:
            self.logger.debug(f"downloading cover from {source}", extra={"url": url})
            response = requests.get(url, timeout=self.timeout_sec)
            response.raise_for_status()

            data = response.content
            if len(data) > 10 * 1024 * 1024:  # > 10MB
                self.logger.warning(f"cover too large ({len(data)} bytes), skipping")
                return None

            self.logger.info(
                "cover downloaded successfully",
                extra={"source": source, "size_bytes": len(data)},
            )
            return data

        except Exception as exc:
            self.logger.debug(f"failed to download cover from {source}: {exc}")
            return None

    def determine_mime_type(self, data: bytes) -> str:
        """Determine MIME type from image data.
        
        Args:
            data: Binary image data
            
        Returns:
            MIME type string (e.g., "image/jpeg", "image/png")
        """
        # Check PNG signature
        if data.startswith(b"\x89PNG"):
            return "image/png"

        # Check JPEG signature
        if data.startswith(b"\xff\xd8\xff"):
            return "image/jpeg"

        # Check WebP signature
        if data.startswith(b"RIFF") and data[8:12] == b"WEBP":
            return "image/webp"

        # Default to JPEG
        return "image/jpeg"
