"""MusicBrainz metadata provider."""
from __future__ import annotations

import logging
import time
from typing import Any

import requests
from rapidfuzz import fuzz

from . import MetadataProvider, ProviderResult


class MusicBrainzProvider(MetadataProvider):
    """Query MusicBrainz API for metadata."""

    BASE_URL = "https://musicbrainz.org/ws/2"
    USER_AGENT = "music-pipeline-worker/1.0"
    REQUEST_DELAY = 1.1  # MusicBrainz requires 1s between requests

    def __init__(self, timeout_sec: float = 10.0) -> None:
        super().__init__()
        self.timeout_sec = timeout_sec
        self.last_request_time = 0.0

    @property
    def provider_name(self) -> str:
        return "musicbrainz"

    def search(
        self,
        query: str,
        artist_hint: str | None = None,
        duration_sec: int | None = None,
    ) -> list[ProviderResult]:
        """Search MusicBrainz for recording metadata.
        
        Args:
            query: Track title or query string
            artist_hint: Optional artist name to improve search
            duration_sec: Optional duration hint to filter results
            
        Returns:
            List of matching recordings, best match first
        """
        self._respect_rate_limit()

        search_query = query
        if artist_hint:
            search_query = f'"{query}" artist:"{artist_hint}"'

        try:
            results = self._search_recordings(search_query)
            
            # Filter by duration if provided
            if duration_sec and results:
                results = self._filter_by_duration(results, duration_sec)

            return results[:5]  # Return top 5 matches
        except Exception as exc:
            self.logger.warning(f"MusicBrainz search failed: {exc}")
            return []

    def _search_recordings(self, query: str) -> list[ProviderResult]:
        """Execute recording search on MusicBrainz."""
        url = f"{self.BASE_URL}/recording"
        params = {
            "query": query,
            "limit": 10,
            "fmt": "json",
        }

        response = requests.get(
            url,
            params=params,
            headers={"User-Agent": self.USER_AGENT},
            timeout=self.timeout_sec,
        )
        response.raise_for_status()
        data = response.json()

        results = []
        for recording in data.get("recordings", []):
            result = self._parse_recording(recording)
            if result:
                results.append(result)

        return results

    def _parse_recording(self, recording: dict[str, Any]) -> ProviderResult | None:
        """Parse MusicBrainz recording into ProviderResult."""
        try:
            title = recording.get("title", "")
            if not title:
                return None

            # Extract artists
            artists = []
            for credit in recording.get("artist-credit", []):
                if isinstance(credit, dict):
                    artist_info = credit.get("artist", {})
                    if artist_info:
                        artists.append(artist_info.get("name", ""))

            # Get duration
            duration_sec = None
            if "length" in recording:
                # MusicBrainz duration is in milliseconds
                duration_sec = recording["length"] // 1000

            # Get album info from releases
            album = ""
            year = None
            cover_url = None
            isrc = None

            releases = recording.get("releases", [])
            if releases:
                first_release = releases[0]
                album = first_release.get("title", "")
                release_date = first_release.get("date", "")
                if release_date:
                    year = int(release_date.split("-")[0])

            # Get ISRC if available
            isrcs = recording.get("isrcs", [])
            if isrcs:
                isrc = isrcs[0]

            return ProviderResult(
                provider_name=self.provider_name,
                title=title,
                artists=artists,
                album=album,
                year=year,
                duration_sec=duration_sec,
                isrc=isrc,
                raw_data={
                    "mbid": recording.get("id"),
                    "disambiguation": recording.get("disambiguation", ""),
                },
            )
        except Exception as exc:
            self.logger.debug(f"Failed to parse MusicBrainz recording: {exc}")
            return None

    def _filter_by_duration(
        self, results: list[ProviderResult], duration_sec: int
    ) -> list[ProviderResult]:
        """Filter results by duration proximity."""
        filtered = []
        for result in results:
            if result.duration_sec is None:
                # Keep results without duration info
                filtered.append(result)
            else:
                # Keep if within 10% tolerance
                diff = abs(result.duration_sec - duration_sec)
                if diff / max(duration_sec, result.duration_sec) <= 0.1:
                    filtered.append(result)

        return filtered

    def _respect_rate_limit(self) -> None:
        """Ensure we respect MusicBrainz rate limits."""
        elapsed = time.time() - self.last_request_time
        if elapsed < self.REQUEST_DELAY:
            time.sleep(self.REQUEST_DELAY - elapsed)
        self.last_request_time = time.time()
