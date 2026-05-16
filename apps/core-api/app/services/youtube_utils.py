"""Utilities for YouTube URL parsing and playlist handling."""

from __future__ import annotations

import re
from enum import Enum
from typing import NamedTuple


class YouTubeURLType(str, Enum):
    """Type of YouTube URL."""
    PLAYLIST = "playlist"
    VIDEO = "video"
    UNKNOWN = "unknown"


class YouTubeURLInfo(NamedTuple):
    """Information extracted from a YouTube URL."""
    url_type: YouTubeURLType
    video_id: str | None = None
    playlist_id: str | None = None


def parse_youtube_url(url: str) -> YouTubeURLInfo:
    """Parse a YouTube URL to determine if it's a playlist or video.
    
    Supports:
    - youtube.com/watch?v=VIDEO_ID (video)
    - youtube.com/watch?v=VIDEO_ID&list=PLAYLIST_ID (video with playlist)
    - youtube.com/playlist?list=PLAYLIST_ID (playlist)
    - youtu.be/VIDEO_ID (short video link)
    - youtube.com/watch?list=PLAYLIST_ID&v=VIDEO_ID (playlist parameter first)
    
    Args:
        url: YouTube URL to parse
        
    Returns:
        YouTubeURLInfo with type and relevant IDs
    """
    if not url:
        return YouTubeURLInfo(url_type=YouTubeURLType.UNKNOWN)
    
    # Remove whitespace
    url = url.strip()
    
    # Pattern for playlist parameter
    playlist_match = re.search(r'[?&]list=([A-Za-z0-9_-]+)', url)
    playlist_id = playlist_match.group(1) if playlist_match else None
    
    # Pattern for video ID
    video_match = re.search(r'(?:youtube\.com/watch\?|youtu\.be/).*?v=([A-Za-z0-9_-]+)', url)
    if not video_match:
        video_match = re.search(r'youtu\.be/([A-Za-z0-9_-]+)', url)
    video_id = video_match.group(1) if video_match else None
    
    # Pattern for playlist-only URL
    if not video_id and re.search(r'youtube\.com/playlist\?list=', url):
        return YouTubeURLInfo(url_type=YouTubeURLType.PLAYLIST, playlist_id=playlist_id)
    
    # If we have both playlist and video, it's a video (list parameter is just context)
    # But we should treat it as a video, not a playlist
    if video_id and playlist_id:
        return YouTubeURLInfo(url_type=YouTubeURLType.VIDEO, video_id=video_id)
    
    # If we have only video
    if video_id:
        return YouTubeURLInfo(url_type=YouTubeURLType.VIDEO, video_id=video_id)
    
    # If we have only playlist
    if playlist_id:
        return YouTubeURLInfo(url_type=YouTubeURLType.PLAYLIST, playlist_id=playlist_id)
    
    return YouTubeURLInfo(url_type=YouTubeURLType.UNKNOWN)


def is_playlist_url(url: str) -> bool:
    """Check if a YouTube URL is a playlist.
    
    Args:
        url: YouTube URL to check
        
    Returns:
        True if URL is a playlist, False otherwise
    """
    info = parse_youtube_url(url)
    return info.url_type == YouTubeURLType.PLAYLIST
