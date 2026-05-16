import pytest
from unittest.mock import AsyncMock, MagicMock
from app.models.imports import ListenBrainzImportRequest
from app.services.listenbrainz_import import ListenBrainzImportService
from app.services.listenbrainz import ListenBrainzService
from app.services.search import SearchService
from app.services.jobs import JobService
from app.models.search import SearchResponse, SearchItem
from app.models.jobs import JobCreatedResponse, JobRecord, JobSource, JobType

@pytest.mark.asyncio
async def test_listenbrainz_import_flow():
    # Mock services
    lb_service = MagicMock(spec=ListenBrainzService)
    search_service = MagicMock(spec=SearchService)
    job_service = MagicMock(spec=JobService)

    lb_service.get_recommendations = AsyncMock(return_value=["mbid1"])
    lb_service.get_recording_details = AsyncMock(return_value={
        "title": "Song Title",
        "artist": "Artist Name",
        "album": "Album Name",
        "mbid": "mbid1"
    })

    search_service.search_youtube = MagicMock(return_value=SearchResponse(
        results=[SearchItem(id="vid1", title="Video Title", url="https://youtube.com/watch?v=vid1", metadata={})]
    ))

    # Correctly mock JobRecord to include all required fields
    mock_job = JobRecord(
        id="job1",
        user_id="user1",
        source=JobSource.youtube,
        job_type=JobType.youtube_track,
        source_ref="https://youtube.com/watch?v=vid1",
        fingerprint="fp1",
        payload={"title": "Song Title"}
    )
    job_service.create_youtube_job = MagicMock(return_value=JobCreatedResponse(job=mock_job, duplicate_of=None))

    import_service = ListenBrainzImportService(lb_service, search_service, job_service)

    request = ListenBrainzImportRequest(user_id="user1", listenbrainz_username="testuser", count=1)
    results = await import_service.import_recommendations(request)

    assert len(results) == 1
    assert results[0]["mbid"] == "mbid1"
    assert results[0]["job_id"] == "job1"

    lb_service.get_recommendations.assert_called_once_with("testuser", 1)
    lb_service.get_recording_details.assert_called_once_with("mbid1")
    search_service.search_youtube.assert_called_once()
    job_service.create_youtube_job.assert_called_once()
