"""Canonical metadata object representing resolved track information."""
from __future__ import annotations

from dataclasses import dataclass, field, asdict
from typing import Any


@dataclass
class CanonicalMetadata:
    """Single source of truth for metadata after resolution."""

    title: str
    artists: list[str]
    album: str
    track_number: int | None = None
    year: int | None = None
    genres: list[str] = field(default_factory=list)
    isrc: str | None = None
    cover_url: str | None = None
    confidence: float = 0.0
    sources: dict[str, dict[str, Any]] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary representation."""
        return asdict(self)

    @property
    def artist_string(self) -> str:
        """Get primary artist as string."""
        return self.artists[0] if self.artists else "Unknown Artist"

    @property
    def is_high_confidence(self) -> bool:
        """Whether confidence exceeds threshold."""
        return self.confidence >= 0.8
