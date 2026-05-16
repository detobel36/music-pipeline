"""YouTube playlist extraction utilities using yt-dlp."""

from __future__ import annotations

import logging
from typing import NamedTuple

from yt_dlp import YoutubeDL


class PlaylistTrack(NamedTuple):
    """Represents a single track in a playlist."""
    video_id: str
    title: str
    duration: int | None = None
    url: str | None = None


class PlaylistInfo(NamedTuple):
    """Information about a YouTube playlist."""
    playlist_id: str
    playlist_title: str
    track_count: int
    tracks: list[PlaylistTrack]


class YouTubePlaylistExtractor:
    """Extracts playlist information from YouTube URLs."""
    
    def __init__(self):
        self.logger = logging.getLogger("services.youtube_playlist")
    
    def extract_playlist(self, url: str) -> PlaylistInfo:
        """Extract playlist information from a YouTube URL.
        
        Args:
            url: YouTube playlist URL
            
        Returns:
            PlaylistInfo containing playlist metadata and track list
            
        Raises:
            RuntimeError: If playlist extraction fails
        """
        try:
            options = {
                "quiet": True,
                "no_warnings": True,
                "extract_flat": "in_playlist",
            }
            
            with YoutubeDL(options) as ydl:
                info = ydl.extract_info(url, download=False)
            
            if not info:
                raise RuntimeError("Failed to extract playlist information")
            
            playlist_id = info.get("id")
            playlist_title = info.get("title", "Unknown Playlist")
            entries = info.get("entries", [])
            
            tracks = []
            for entry in entries:
                if entry:
                    video_id = entry.get("id")
                    title = entry.get("title", "Unknown")
                    duration = entry.get("duration")
                    url = entry.get("url")
                    
                    if video_id:
                        tracks.append(PlaylistTrack(
                            video_id=video_id,
                            title=title,
                            duration=duration,
                            url=url or f"https://www.youtube.com/watch?v={video_id}"
                        ))
            
            self.logger.info(
                f"Extracted playlist '{playlist_title}' with {len(tracks)} tracks",
                extra={"playlist_id": playlist_id, "track_count": len(tracks)}
            )
            
            return PlaylistInfo(
                playlist_id=playlist_id,
                playlist_title=playlist_title,
                track_count=len(tracks),
                tracks=tracks
            )
        
        except Exception as exc:
            self.logger.error(f"Failed to extract playlist: {str(exc)}")
            raise RuntimeError(f"Failed to extract playlist information: {str(exc)}") from exc
