from __future__ import annotations

import re
from typing import Any

from fastapi import HTTPException, status
from yt_dlp import YoutubeDL
from yt_dlp.utils import DownloadError

from app.models.search import SearchItem, SearchResponse, YouTubeSearchRequest


class SearchService:
    def __init__(self) -> None:
        self._ydl_options: dict[str, Any] = {
            "quiet": True,
            "no_warnings": True,
            "extract_flat": True,
            "skip_download": True,
            "noplaylist": True,
        }

    def search_youtube(self, request: YouTubeSearchRequest) -> SearchResponse:
        query = request.query.strip()
        if not query:
            return SearchResponse(results=[])

        search_term = f"ytsearch{request.limit * 2}:{query}"  # Get more results to filter

        try:
            with YoutubeDL(self._ydl_options) as ydl:
                payload = ydl.extract_info(search_term, download=False)
        except DownloadError as exc:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="YouTube search failed",
            ) from exc

        entries = payload.get("entries") or []
        results: list[SearchItem] = []
        
        # Keywords to avoid in results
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
        
        for rank, entry in enumerate(entries, start=1):
            if not isinstance(entry, dict):
                continue

            video_id = entry.get("id")
            webpage_url = entry.get("webpage_url") or entry.get("url")
            title = entry.get("title") or "Untitled"
            
            if not video_id:
                continue

            # Filter out low-quality results
            is_low_quality = False
            for keyword in low_quality_keywords:
                if re.search(keyword, title, re.IGNORECASE):
                    is_low_quality = True
                    break
            
            if is_low_quality:
                continue

            if webpage_url and not str(webpage_url).startswith("http"):
                webpage_url = f"https://www.youtube.com/watch?v={video_id}"
            elif not webpage_url:
                webpage_url = f"https://www.youtube.com/watch?v={video_id}"

            results.append(
                SearchItem(
                    id=video_id,
                    title=title,
                    url=webpage_url,
                    metadata={
                        "provider": "youtube",
                        "rank": rank,
                        "channel": entry.get("channel") or entry.get("uploader"),
                        "channel_id": entry.get("channel_id") or entry.get("uploader_id"),
                        "description": entry.get("description"),
                        "duration": entry.get("duration"),
                        "live_status": entry.get("live_status"),
                        "published": entry.get("upload_date"),
                        "thumbnail": entry.get("thumbnail"),
                    },
                )
            )
            if len(results) >= request.limit:
                break

        return SearchResponse(results=results)
