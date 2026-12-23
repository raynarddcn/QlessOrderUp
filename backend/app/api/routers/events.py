"""Server-Sent Events endpoint that pushes live updates to the browser."""

from __future__ import annotations

import asyncio
import logging

from fastapi import APIRouter, Request
from fastapi.responses import StreamingResponse

from app.core.events import broker

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/events", tags=["events"])

# How often to send a comment line so proxies do not drop an idle connection.
KEEPALIVE_SECONDS = 15


@router.get("")
async def stream_events(request: Request) -> StreamingResponse:
    """Open a live event stream for the signed-in client.

    Channels are decided per connection: ``public`` for everyone, plus the
    user's own channel, their stall's channel (vendors) and ``admin`` for
    administrators.
    """
    channels = ["public"]
    user = getattr(request.state, "user", None)
    if user is not None:
        channels.append(f"user:{user.id}")
        if getattr(user, "role", None) == "vendor" and getattr(user, "stall_id", None):
            channels.append(f"stall:{user.stall_id}")
        if getattr(user, "role", None) == "admin":
            channels.append("admin")

    queue = broker.subscribe(channels)

    async def event_generator():
        try:
            yield ": connected\n\n"
            while True:
                if await request.is_disconnected():
                    break
                try:
                    payload = await asyncio.wait_for(queue.get(), timeout=KEEPALIVE_SECONDS)
                except asyncio.TimeoutError:
                    yield ": keepalive\n\n"
                    continue
                yield broker.format_sse(payload)
        except asyncio.CancelledError:  # pragma: no cover - client went away
            raise
        finally:
            broker.unsubscribe(channels, queue)

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache, no-transform",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
