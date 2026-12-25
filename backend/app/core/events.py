"""In-process publish/subscribe broker that feeds the Server-Sent Events stream.

The app runs as a single process (SQLite + one uvicorn worker), so a plain
in-memory broker is enough -- no Redis, as the project spec requires.

Publishing can happen from a synchronous request handler (which FastAPI runs
in a worker thread), so every publish is scheduled onto the event loop with
``call_soon_threadsafe`` instead of touching the queues directly.
"""

from __future__ import annotations

import asyncio
import json
import logging
from collections import defaultdict
from collections.abc import Iterable
from typing import Any

logger = logging.getLogger(__name__)

# Event names used across the app. Keeping them in one place stops typos from
# silently breaking the live UI.
EVENT_STOCK_UPDATED = "stock.updated"
EVENT_MENU_UPDATED = "menu.updated"
EVENT_SLOT_UPDATED = "slot.updated"
EVENT_SLOT_UPDATED = "slot.updated"
EVENT_TICKET_STATUS = "ticket.status"
EVENT_ORDER_PAID = "order.paid"
EVENT_GROUP_UPDATED = "group.updated"
EVENT_NOTIFICATION = "notification"


class EventBroker:
    """Fan-out of small JSON events to any number of SSE subscribers."""

    def __init__(self) -> None:
        self._subscribers: dict[str, set[asyncio.Queue[dict[str, Any]]]] = defaultdict(set)
        self._loop: asyncio.AbstractEventLoop | None = None

    # -- lifecycle ---------------------------------------------------------
    def bind_loop(self, loop: asyncio.AbstractEventLoop) -> None:
        """Remember the event loop so thread-safe publishing is possible."""
        self._loop = loop

    # -- subscription ------------------------------------------------------
    def subscribe(self, channels: Iterable[str]) -> asyncio.Queue[dict[str, Any]]:
        """Register a new subscriber and return the queue it should read from."""
        queue: asyncio.Queue[dict[str, Any]] = asyncio.Queue(maxsize=100)
        for channel in channels:
            self._subscribers[channel].add(queue)
        return queue

    def unsubscribe(self, channels: Iterable[str], queue: asyncio.Queue[dict[str, Any]]) -> None:
        """Remove a subscriber from every channel it joined."""
        for channel in channels:
            self._subscribers[channel].discard(queue)
            if not self._subscribers[channel]:
                del self._subscribers[channel]

    def subscriber_count(self) -> int:
        """Number of live SSE connections (shown on the admin load panel)."""
        return len({id(q) for queues in self._subscribers.values() for q in queues})

    # -- publishing --------------------------------------------------------
    def publish(self, channel: str, event: str, data: dict[str, Any] | None = None) -> None:
        """Publish an event to one channel; safe to call from any thread."""
        payload = {"event": event, "channel": channel, "data": data or {}}
        loop = self._loop
        if loop is None or not loop.is_running():
            logger.debug("dropping event %s on %s: no running event loop", event, channel)
            return
        loop.call_soon_threadsafe(self._dispatch, channel, payload)

    def publish_many(self, channels: Iterable[str], event: str, data: dict[str, Any] | None = None) -> None:
        """Publish the same event to several channels."""
        for channel in channels:
            self.publish(channel, event, data)

    def _dispatch(self, channel: str, payload: dict[str, Any]) -> None:
        for queue in list(self._subscribers.get(channel, ())):
            try:
                queue.put_nowait(payload)
            except asyncio.QueueFull:
                # A slow client must never block the app: drop its oldest event.
                try:
                    queue.get_nowait()
                    queue.put_nowait(payload)
                except (asyncio.QueueEmpty, asyncio.QueueFull):
                    logger.debug("dropping event for a saturated subscriber")

    @staticmethod
    def format_sse(payload: dict[str, Any]) -> str:
        """Render a payload as an SSE frame."""
        return f"event: {payload['event']}\ndata: {json.dumps(payload['data'], ensure_ascii=False)}\n\n"


broker = EventBroker()
