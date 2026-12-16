import asyncio
from unittest.mock import AsyncMock, MagicMock

from redis.exceptions import ConnectionError

from app.services import events


def test_publication_event(monkeypatch):
    monkeypatch.setenv("REDIS_URL", "redis://example.invalid")
    redis, channel = MagicMock(), MagicMock()
    redis.__aenter__.return_value = redis
    redis.publish = AsyncMock()
    redis.pubsub.return_value.__aenter__.return_value = channel
    channel.subscribe = AsyncMock()
    channel.get_message = AsyncMock(side_effect=[None, {"type": "message", "data": b"42"}])
    monkeypatch.setattr(events.Redis, "from_url", lambda *args, **kwargs: redis)

    async def scenario():
        stream = events.events()
        assert await anext(stream) == ": connected\n\n"
        await events.publish(42)
        assert await anext(stream) == "data: 42\n\n"
        await stream.aclose()

    asyncio.run(scenario())
    channel.subscribe.assert_awaited_once_with(events.CHANNEL)
    redis.publish.assert_awaited_once_with(events.CHANNEL, "42")


def test_outage(monkeypatch):
    monkeypatch.setenv("REDIS_URL", "redis://example.invalid")
    factory = MagicMock(side_effect=ConnectionError("offline"))
    monkeypatch.setattr(events.Redis, "from_url", factory)
    asyncio.run(events.publish(1))
    assert "retry:" in asyncio.run(anext(events.events()))
