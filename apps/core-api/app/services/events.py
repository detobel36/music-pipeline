from __future__ import annotations

from collections import deque

from app.models.events import EventRecord


class EventService:
    def __init__(self, max_events: int = 100) -> None:
        self._events: deque[EventRecord] = deque(maxlen=max_events)

    def publish(self, event: EventRecord) -> None:
        self._events.append(event)

    def list_events(self) -> list[EventRecord]:
        return list(self._events)
