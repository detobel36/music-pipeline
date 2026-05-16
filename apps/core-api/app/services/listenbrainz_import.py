from __future__ import annotations

import asyncio
import logging
from typing import Any

from app.models.imports import YouTubeImportRequest, ListenBrainzImportRequest
from app.models.search import YouTubeSearchRequest
from app.services.jobs import JobService
from app.services.listenbrainz import ListenBrainzService
from app.services.search import SearchService


class ListenBrainzImportService:
    def __init__(
        self,
        lb_service: ListenBrainzService,
        search_service: SearchService,
        job_service: JobService,
    ) -> None:
        self.lb_service = lb_service
        self.search_service = search_service
        self.job_service = job_service
        self.logger = logging.getLogger("services.listenbrainz_import")

    async def import_recommendations(self, request: ListenBrainzImportRequest) -> list[dict[str, Any]]:
        """Fetch recommendations, search on YouTube, and create jobs."""
        self.logger.info(f"Starting ListenBrainz import for user {request.listenbrainz_username}")

        # 1. Get recommendations
        mbids = await self.lb_service.get_recommendations(request.listenbrainz_username, request.count)
        if not mbids:
            return []

        results = []
        for i, mbid in enumerate(mbids):
            # MusicBrainz Rate Limiting: 1 request per second
            if i > 0:
                await asyncio.sleep(1)

            # 2. Get track details
            details = await self.lb_service.get_recording_details(mbid)
            if not details:
                continue

            title = details["title"]
            artist = details["artist"]
            album = details["album"]

            # 3. Search on YouTube
            query = f"{artist} - {title}"
            search_request = YouTubeSearchRequest(query=query, limit=1)
            search_results = self.search_service.search_youtube(search_request)

            if not search_results.results:
                self.logger.warning(f"No YouTube results for {query}")
                continue

            best_match = search_results.results[0]

            # 4. Create job
            job_request = YouTubeImportRequest(
                user_id=request.user_id,
                url=best_match.url,
                metadata={
                    "title": title,
                    "artist": artist,
                    "album": album,
                    "mbid": mbid,
                    "source": "listenbrainz_recommendation"
                }
            )

            created = self.job_service.create_youtube_job(job_request)
            results.append({
                "mbid": mbid,
                "title": title,
                "artist": artist,
                "youtube_url": best_match.url,
                "job_id": created.job.id,
                "duplicate_of": created.duplicate_of
            })

        return results
