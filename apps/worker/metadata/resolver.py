"""Metadata resolution orchestrator - queries multiple providers and selects best match."""
from __future__ import annotations

import logging
from typing import Any

from .canonical import CanonicalMetadata
from .normalization import MetadataNormalizer
from .scoring import MetadataScorer
from .providers import ProviderResult
from .providers.youtube import YouTubeProvider
from .providers.musicbrainz import MusicBrainzProvider
from .providers.deezer import DeezerProvider


class MetadataResolver:
    """Orchestrates multi-source metadata resolution."""

    def __init__(
        self,
        musicbrainz_timeout_sec: float = 10.0,
        deezer_timeout_sec: float = 10.0,
    ) -> None:
        self.logger = logging.getLogger("worker.metadata.resolver")
        self.normalizer = MetadataNormalizer()
        self.scorer = MetadataScorer()
        self.youtube_provider = YouTubeProvider()
        self.musicbrainz_provider = MusicBrainzProvider(timeout_sec=musicbrainz_timeout_sec)
        self.deezer_provider = DeezerProvider(timeout_sec=deezer_timeout_sec)

    def resolve(
        self,
        youtube_info: dict[str, Any],
        provided_metadata: dict[str, Any] | None = None,
    ) -> CanonicalMetadata:
        """Resolve metadata from YouTube download info using multiple providers.
        
        Flow:
        1. Extract YouTube metadata
        2. Normalize to get artist/title guesses
        3. Query MusicBrainz and Deezer
        4. Score all matches
        5. Select best match
        6. Build canonical metadata
        
        Args:
            youtube_info: yt-dlp extract_info result
            
        Returns:
            CanonicalMetadata with confidence score
        """
        self.logger.info(
            "starting metadata resolution",
            extra={"title": youtube_info.get("title"), "has_provided_metadata": provided_metadata is not None},
        )

        # Step 0: Check if high-confidence metadata was provided by core-api
        if provided_metadata and provided_metadata.get("title") and provided_metadata.get("artist"):
            self.logger.info(
                "using provided metadata",
                extra={
                    "title": provided_metadata.get("title"),
                    "artist": provided_metadata.get("artist"),
                    "source": provided_metadata.get("source"),
                },
            )
            return CanonicalMetadata(
                title=provided_metadata["title"],
                artists=[provided_metadata["artist"]],
                album=provided_metadata.get("album") or "Unknown Album",
                confidence=1.0,  # Explicitly provided metadata is trusted
                sources={
                    "provided": provided_metadata,
                    "youtube": {
                        "title": youtube_info.get("title"),
                        "artist": youtube_info.get("uploader"),
                    }
                }
            )

        # Step 1: Extract YouTube metadata
        youtube_result = self.youtube_provider.extract_from_info(youtube_info)
        self.logger.debug(
            "youtube metadata extracted",
            extra={
                "title": youtube_result.title,
                "artist": youtube_result.artists[0] if youtube_result.artists else "unknown",
            },
        )

        # Step 2: Normalize to get guesses
        normalized = self.normalizer.normalize_youtube_title(youtube_result.title)
        self.logger.debug(
            "metadata normalized",
            extra={
                "artist_guess": normalized.artist_guess,
                "title_guess": normalized.title_guess,
            },
        )

        # Use YouTube metadata as fallback
        artist_guess = normalized.artist_guess or youtube_result.artists[0] if youtube_result.artists else "Unknown"
        title_guess = normalized.title_guess or youtube_result.title

        # Step 3: Query external providers
        musicbrainz_results = self.musicbrainz_provider.search(
            title_guess,
            artist_hint=artist_guess,
            duration_sec=youtube_result.duration_sec,
        )
        self.logger.debug(
            "musicbrainz results",
            extra={"count": len(musicbrainz_results)},
        )

        deezer_results = self.deezer_provider.search(
            title_guess,
            artist_hint=artist_guess,
            duration_sec=youtube_result.duration_sec,
        )
        self.logger.debug(
            "deezer results",
            extra={"count": len(deezer_results)},
        )

        # Step 4: Score all matches
        all_candidates = []

        # Score YouTube result
        youtube_score = 0.5  # Base confidence for YouTube as origin
        all_candidates.append({
            "confidence": youtube_score,
            "source": "youtube",
            "result": youtube_result,
        })

        # Score MusicBrainz results
        for mb_result in musicbrainz_results:
            confidence = self.scorer.score_metadata_match(
                normalized_title=title_guess,
                normalized_artist=artist_guess,
                provider_title=mb_result.title,
                provider_artist=mb_result.artists[0] if mb_result.artists else "",
                provider_album=mb_result.album,
                duration_youtube_sec=youtube_result.duration_sec,
                duration_provider_sec=mb_result.duration_sec,
            )
            all_candidates.append({
                "confidence": confidence,
                "source": "musicbrainz",
                "result": mb_result,
            })

        # Score Deezer results
        for dz_result in deezer_results:
            confidence = self.scorer.score_metadata_match(
                normalized_title=title_guess,
                normalized_artist=artist_guess,
                provider_title=dz_result.title,
                provider_artist=dz_result.artists[0] if dz_result.artists else "",
                provider_album=dz_result.album,
                duration_youtube_sec=youtube_result.duration_sec,
                duration_provider_sec=dz_result.duration_sec,
            )
            all_candidates.append({
                "confidence": confidence,
                "source": "deezer",
                "result": dz_result,
            })

        # Step 5: Select best match
        candidates_ranked = self.scorer.rank_matches(all_candidates)
        if not candidates_ranked:
            return self._fallback_canonical(youtube_result)

        best_candidate = candidates_ranked[0]
        self.logger.info(
            "best match selected",
            extra={
                "confidence": best_candidate["confidence"],
                "source": best_candidate["source"],
            },
        )

        # Step 6: Build canonical metadata
        best_result = best_candidate["result"]
        canonical = CanonicalMetadata(
            title=best_result.title,
            artists=best_result.artists or ["Unknown Artist"],
            album=best_result.album or "Unknown Album",
            track_number=best_result.track_number,
            year=best_result.year,
            genres=best_result.genres or [],
            isrc=best_result.isrc,
            cover_url=best_result.cover_url,
            confidence=best_candidate["confidence"],
            sources={
                "youtube": {
                    "title": youtube_result.title,
                    "artist": youtube_result.artists[0] if youtube_result.artists else "",
                },
                "musicbrainz": self._best_from_source("musicbrainz", all_candidates),
                "deezer": self._best_from_source("deezer", all_candidates),
            },
        )

        self.logger.info(
            "metadata resolution complete",
            extra={
                "title": canonical.title,
                "artist": canonical.artist_string,
                "confidence": canonical.confidence,
                "is_high_confidence": canonical.is_high_confidence,
            },
        )

        return canonical

    def _fallback_canonical(self, youtube_result: ProviderResult) -> CanonicalMetadata:
        """Create canonical metadata from YouTube only as fallback."""
        self.logger.warning("falling back to youtube-only metadata")
        return CanonicalMetadata(
            title=youtube_result.title,
            artists=youtube_result.artists or ["Unknown Artist"],
            album="",
            confidence=0.5,
            sources={
                "youtube": {
                    "title": youtube_result.title,
                    "artist": youtube_result.artists[0] if youtube_result.artists else "",
                },
            },
        )

    def _best_from_source(
        self, source_name: str, candidates: list[dict]
    ) -> dict[str, Any]:
        """Get best result for a given source."""
        for candidate in candidates:
            if candidate["source"] == source_name:
                result = candidate["result"]
                return {
                    "title": result.title,
                    "artist": result.artists[0] if result.artists else "",
                    "album": result.album,
                    "confidence": candidate["confidence"],
                }
        return {}
