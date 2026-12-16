"""Redis Pub/Sub для новых публикаций. Без Redis основное API продолжает работать."""

import logging
import os
from collections.abc import AsyncIterator

from redis.asyncio import Redis
from redis.asyncio.client import PubSub
from redis.exceptions import RedisError

logger = logging.getLogger(__name__)
CHANNEL = "blog:published"


async def publish(article_id: int) -> None:
    url = os.getenv("REDIS_URL")
    if not url:
        return
    try:
        async with Redis.from_url(url, socket_connect_timeout=1, socket_timeout=2) as redis:
            await redis.publish(CHANNEL, str(article_id))
    except RedisError:
        # Публикация уже сохранена в SQLite. Сбой уведомления не отменяет её.
        logger.warning("Не удалось отправить уведомление в Redis")


async def events() -> AsyncIterator[str]:
    url = os.getenv("REDIS_URL")
    if not url:
        yield "event: offline\ndata: disabled\n\n"
        return
    try:
        async with (
            Redis.from_url(url, socket_connect_timeout=2) as redis,
            redis.pubsub() as channel,
        ):
            await channel.subscribe(CHANNEL)
            async for message in listen(channel):
                yield message
    except RedisError:
        yield "retry: 10000\n\n"


async def listen(channel: PubSub) -> AsyncIterator[str]:
    while True:
        # Таймер поддерживает соединение даже при пустой ленте.
        msg = await channel.get_message(timeout=15)
        if msg and msg["type"] == "message":
            yield f"data: {int(msg['data'])}\n\n"
        else:
            yield ": connected\n\n"
