"""Deezer metadata provider."""
from __future__ import annotations

import logging
from typing import Any

import requests

from . import MetadataProvider, ProviderResult


class DeezerProvider(MetadataProvider):
    """Query Deezer API for metadata."""

    BASE_URL = "https://api.deezer.com"

    def __init__(self, timeout_sec: float = 10.0) -> None:
        super().__init__()
        self.timeout_sec = timeout_sec

    @property
    def provider_name(self) -> str:
        return "deezer"

    def search(
        self,
        query: str,
        artist_hint: str | None = None,
        duration_sec: int | None = None,
    ) -> list[ProviderResult]:
        """Search Deezer for track metadata.
        
        Args:
            query: Track title or query string
            artist_hint: Optional artist name to improve search
            duration_sec: Optional duration hint to filter results
            
        Returns:
            List of matching tracks, best match first
        """
        search_query = query
        if artist_hint:
            search_query = f"{artist_hint} {query}"

        try:
            results = self._search_tracks(search_query)
            
            # Filter by duration if provided
            if duration_sec and results:
                results = self._filter_by_duration(results, duration_sec)

            return results[:5]  # Return top 5 matches
        except Exception as exc:
            self.logger.warning(f"Deezer search failed: {exc}")
            return []

    def _search_tracks(self, query: str) -> list[ProviderResult]:
        """Execute track search on Deezer."""
        url = f"{self.BASE_URL}/search"
        params = {
            "q": query,
            "limit": 10,
        }

        response = requests.get(url, params=params, timeout=self.timeout_sec)
        response.raise_for_status()
        data = response.json()

        results = []
        for track in data.get("data", []):
            result = self._parse_track(track)
            if result:
                results.append(result)

        return results

    def _parse_track(self, track: dict[str, Any]) -> ProviderResult | None:
        """Parse Deezer track into ProviderResult."""
        try:
            title = track.get("title", "")
            if not title:
                return None

            # Extract artist(s)
            artists = []
            artist_obj = track.get("artist", {})
            if artist_obj:
                artists.append(artist_obj.get("name", ""))

            # Get album info
            album = ""
            album_obj = track.get("album", {})
            if album_obj:
                album = album_obj.get("title", "")

            # Get duration
            duration_sec = track.get("duration", None)

            # Get cover URL
            cover_url = None
            if album_obj:
                cover_url = album_obj.get("cover_big", album_obj.get("cover", None))

            # Get release year
            year = None
            if album_obj:
                release_date = album_obj.get("release_date", "")
                if release_date:
                    year = int(release_date.split("-")[0])

            return ProviderResult(
                provider_name=self.provider_name,
                title=title,
                artists=artists,
                album=album,
                year=year,
                duration_sec=duration_sec,
                cover_url=cover_url,
                raw_data={
                    "deezer_id": track.get("id"),
                    "preview_url": track.get("preview"),
                    "link": track.get("link"),
                },
            )
        except Exception as exc:
            self.logger.debug(f"Failed to parse Deezer track: {exc}")
            return None

    def _filter_by_duration(
        self, results: list[ProviderResult], duration_sec: int
    ) -> list[ProviderResult]:
        """Filter results by duration proximity."""
        filtered = []
        for result in results:
            if result.duration_sec is None:
                filtered.append(result)
            else:
                # Keep if within 10% tolerance
                diff = abs(result.duration_sec - duration_sec)
                if diff / max(duration_sec, result.duration_sec) <= 0.1:
                    filtered.append(result)

        return filtered
