"""Confidence scoring for metadata matches."""
from __future__ import annotations

import logging
from rapidfuzz import fuzz


class MetadataScorer:
    """Compute confidence scores for metadata matches."""

    def __init__(self) -> None:
        self.logger = logging.getLogger("worker.metadata.scoring")

    def score_metadata_match(
        self,
        normalized_title: str,
        normalized_artist: str,
        provider_title: str,
        provider_artist: str,
        provider_album: str | None = None,
        duration_youtube_sec: int | None = None,
        duration_provider_sec: int | None = None,
    ) -> float:
        """
        Compute confidence score for a metadata match.
        
        Score is 0.0-1.0 based on:
        - Artist similarity (high weight: 40%)
        - Title similarity (high weight: 40%)
        - Duration proximity (10%)
        - Album consistency bonus (10%)
        """
        score = 0.0

        # Artist similarity (40% weight)
        artist_ratio = self._fuzzy_ratio(normalized_artist, provider_artist)
        score += artist_ratio * 0.40

        # Title similarity (40% weight)
        title_ratio = self._fuzzy_ratio(normalized_title, provider_title)
        score += title_ratio * 0.40

        # Duration proximity (10% weight)
        if duration_youtube_sec and duration_provider_sec:
            duration_score = self._duration_proximity_score(
                duration_youtube_sec, duration_provider_sec
            )
            score += duration_score * 0.10

        # Album consistency bonus (10% weight)
        if provider_album and normalized_artist:
            if self._fuzzy_ratio(normalized_artist, provider_artist) > 0.85:
                score += 0.10
            elif provider_album.lower() not in ("unknown", "various"):
                score += 0.05

        return min(score, 1.0)

    def _fuzzy_ratio(self, str1: str, str2: str) -> float:
        """Compute fuzzy match ratio between two strings."""
        if not str1 or not str2:
            return 0.0
        
        # Use token_sort_ratio for better matching despite word order
        ratio = fuzz.token_sort_ratio(str1.lower(), str2.lower()) / 100.0
        return ratio

    def _duration_proximity_score(
        self, duration1_sec: int, duration2_sec: int
    ) -> float:
        """Score how close two durations are."""
        if duration1_sec <= 0 or duration2_sec <= 0:
            return 0.5
        
        diff = abs(duration1_sec - duration2_sec)
        max_duration = max(duration1_sec, duration2_sec)
        
        # Allow 5% tolerance
        if diff / max_duration <= 0.05:
            return 1.0
        # Allow 15% tolerance
        elif diff / max_duration <= 0.15:
            return 0.7
        # Too different
        else:
            return 0.2

    def rank_matches(
        self,
        matches: list[dict],
    ) -> list[dict]:
        """Sort matches by confidence score."""
        return sorted(matches, key=lambda x: x.get("confidence", 0), reverse=True)
