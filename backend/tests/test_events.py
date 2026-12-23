"""Tests for the in-process event broker behind the SSE stream."""

from __future__ import annotations

import asyncio
import threading

from app.core.events import EventBroker


def test_a_subscriber_receives_a_published_event() -> None:
    async def scenario() -> dict:
        broker = EventBroker()
        broker.bind_loop(asyncio.get_running_loop())
        queue = broker.subscribe(["public"])
        broker.publish("public", "menu.updated", {"stall_id": 1})
        await asyncio.sleep(0.05)
        return queue.get_nowait()

    payload = asyncio.run(scenario())
    assert payload["event"] == "menu.updated"
    assert payload["data"] == {"stall_id": 1}


def test_an_event_published_from_a_worker_thread_arrives() -> None:
    """The routers are synchronous, so publishing happens in a threadpool."""

    async def scenario() -> dict:
        broker = EventBroker()
        broker.bind_loop(asyncio.get_running_loop())
        queue = broker.subscribe(["public"])

        def publish() -> None:
            broker.publish("public", "menu.updated", {"stall_id": 2})

        worker = threading.Thread(target=publish)
        worker.start()
        worker.join()
        await asyncio.sleep(0.1)
        return queue.get_nowait()

    payload = asyncio.run(scenario())
    assert payload["event"] == "menu.updated"
    assert payload["data"] == {"stall_id": 2}


def test_only_the_channels_that_joined_receive_an_event() -> None:
    async def scenario() -> tuple[list, list]:
        broker = EventBroker()
        broker.bind_loop(asyncio.get_running_loop())
        public = broker.subscribe(["public"])
        stall = broker.subscribe(["stall:1"])

        broker.publish("stall:1", "menu.updated", {"stall_id": 1})
        await asyncio.sleep(0.05)
        return (public, stall)

    public, stall = asyncio.run(scenario())
    assert public.empty()
    assert not stall.empty()


def test_a_saturated_subscriber_does_not_block_the_publisher() -> None:
    async def scenario() -> bool:
        broker = EventBroker()
        broker.bind_loop(asyncio.get_running_loop())
        queue = broker.subscribe(["public"])

        for index in range(150):  # more than the queue holds
            broker.publish("public", "menu.updated", {"n": index})
        await asyncio.sleep(0.05)
        return queue.qsize() == 100

    assert asyncio.run(scenario()) is True


def test_unsubscribing_stops_the_events() -> None:
    async def scenario() -> bool:
        broker = EventBroker()
        broker.bind_loop(asyncio.get_running_loop())
        queue = broker.subscribe(["public"])
        broker.unsubscribe(["public"], queue)
        broker.publish("public", "menu.updated", {})
        await asyncio.sleep(0.05)
        return queue.empty()

    assert asyncio.run(scenario()) is True


def test_publishing_without_a_loop_is_dropped_rather_than_crashing() -> None:
    broker = EventBroker()
    broker.publish("public", "menu.updated", {})  # no loop bound yet
