"""Metadata normalization - extract artist/title from raw strings."""
from __future__ import annotations

import re
import logging
from typing import NamedTuple


class NormalizedMetadata(NamedTuple):
    """Normalized artist and title guesses."""

    artist_guess: str
    title_guess: str


class MetadataNormalizer:
    """Deterministic normalization of raw metadata strings."""

    def __init__(self) -> None:
        self.logger = logging.getLogger("worker.metadata.normalization")

    def normalize_youtube_title(self, title: str) -> NormalizedMetadata:
        """Extract artist and title from YouTube video title.
        
        Handles both single and multiple artists:
        - "Daft Punk - Around the World (Official Video)" 
          -> artist: "Daft Punk", title: "Around the World"
        - "Coldplay - Yellow [Official Music Video]"
          -> artist: "Coldplay", title: "Yellow"
        - "Stromae, Pomme - Ma Meilleure Ennemie (from Arcane)"
          -> artist: "Stromae, Pomme", title: "Ma Meilleure Ennemie"
        """
        title = title.strip()

        # Try to split on dash first (most common format: "Artist - Title")
        artist_guess = ""
        title_guess = title
        
        if " - " in title:
            parts = title.split(" - ", 1)
            artist_guess = parts[0].strip()
            title_guess = parts[1].strip()
        
        # Remove common suffixes/markers from title
        title_guess = self._remove_noise(title_guess)
        
        # Also clean up artist guess from noise patterns
        artist_guess = self._remove_noise(artist_guess)
        
        return NormalizedMetadata(
            artist_guess=artist_guess,
            title_guess=title_guess,
        )

    def _remove_noise(self, text: str) -> str:
        """Remove common metadata noise from strings."""
        # Patterns to remove - official versions and metadata
        patterns = [
            # Official video markers
            r"\(Official Video\)",
            r"\(Official Music Video\)",
            r"\(Official Video Clip\)",
            r"\(Clip officiel\)",
            r"\(Official Lyric Video\)",
            r"\(Lyric Video\)",
            r"\[Official Video\]",
            r"\[Official Music Video\]",
            r"\[Official Lyric Video\]",
            # Lyrics
            r"\(Lyrics\)",
            r"\(Official Lyrics\)",
            r"\(Paroles\)",
            r"\[Official Lyrics\]",
            # Quality/Format markers
            r"\[HD\]",
            r"\[4K\]",
            r"\[8K\]",
            r"\(HD\)",
            r"\(4K\)",
            r"\(8K\)",
            # Versions
            r"\(Remastered\)",
            r"\[Remastered\]",
            r"\(Remaster\)",
            r"\[Remaster\]",
            r"\(Extended\)",
            r"\[Extended\]",
            r"\(Remix\)",
            r"\[Remix\]",
            r"\(Reprise\)",
            r"\[Reprise\]",
            r"\(single version\)",
            r"\[single version\]",
            r"\(Single\)",
            r"\[Single\]",
            # Live/Cover
            r"\(Cover\)",
            r"\[Cover\]",
            r"\(Live\)",
            r"\[Live\]",
            r"\(Live Session\)",
            r"\[Live Session\]",
            # Collaboration markers (will be handled separately)
            r"feat\.",
            r"ft\.",
            r"Featuring",
        ]
        
        result = text
        for pattern in patterns:
            result = re.sub(pattern, "", result, flags=re.IGNORECASE)
        
        # Clean up whitespace
        result = re.sub(r"\s+", " ", result).strip()
        
        return result

    def _is_low_quality_result(self, title: str, artist: str = "") -> bool:
        """Check if result is likely a compilation or low-quality match.
        
        Returns True if the title/artist suggests it's not a proper track recording.
        """
        # Words to avoid in title or artist
        low_quality_keywords = [
            r"\bAwards?\b",
            r"\bHits?\b",
            r"\bBest of\b",
            r"\bGreatest Hits?\b",
            r"\bCompilation\b",
            r"\bMashup\b",
            r"\bMix\b",
            r"\bMedley\b",
            r"\bPlaylist\b",
            r"\bCollection\b",
        ]
        
        combined_text = f"{title} {artist}".lower()
        for keyword in low_quality_keywords:
            if re.search(keyword, combined_text, re.IGNORECASE):
                return True
        
        return False

    def extract_artist_from_parentheses(self, text: str) -> str | None:
        """Try to extract artist name from common patterns."""
        # Look for "by Artist" pattern
        match = re.search(r"by\s+([^(\[\]]+)", text, re.IGNORECASE)
        if match:
            return match.group(1).strip()
        
        # Look for "Artist:" pattern
        match = re.search(r"([^-:]+):\s", text)
        if match:
            return match.group(1).strip()
        
        return None
