"""Metadata providers - abstract base and interface."""
from __future__ import annotations

from abc import ABC, abstractmethod
import logging
from dataclasses import dataclass
from typing import Any


@dataclass
class ProviderResult:
    """Result from a metadata provider query."""

    provider_name: str
    title: str
    artists: list[str]
    album: str
    track_number: int | None = None
    year: int | None = None
    genres: list[str] | None = None
    isrc: str | None = None
    cover_url: str | None = None
    duration_sec: int | None = None
    raw_data: dict[str, Any] | None = None


class MetadataProvider(ABC):
    """Abstract base for metadata providers."""

    def __init__(self) -> None:
        self.logger = logging.getLogger(f"worker.metadata.provider.{self.provider_name}")

    @property
    @abstractmethod
    def provider_name(self) -> str:
        """Unique provider identifier."""
        pass

    @abstractmethod
    def search(
        self,
        query: str,
        artist_hint: str | None = None,
        duration_sec: int | None = None,
    ) -> list[ProviderResult]:
        """Search for track metadata.
        
        Args:
            query: Search query (typically track title)
            artist_hint: Optional artist name hint
            duration_sec: Optional duration hint in seconds
            
        Returns:
            List of matching results, best match first
        """
        pass
