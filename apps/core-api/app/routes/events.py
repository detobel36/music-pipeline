from __future__ import annotations

import asyncio

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse

from app.dependencies import get_event_service
from app.services.events import EventService

router = APIRouter(tags=["events"])


@router.get("/events")
async def stream_events(service: EventService = Depends(get_event_service)) -> StreamingResponse:
    async def event_generator():
        while True:
            events = service.list_events()
            if events:
                latest = events[-1]
                yield f"event: {latest.type}\n"
                yield f"data: {latest.model_dump_json()}\n\n"
            else:
                yield "event: heartbeat\ndata: {}\n\n"
            await asyncio.sleep(2)

    return StreamingResponse(event_generator(), media_type="text/event-stream")
