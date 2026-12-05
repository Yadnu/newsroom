"""The worker survives a dropped Redis connection (task 10.3). No Redis needed: a fake server
answers RESP, then drops the socket the way Upstash drops idle connections."""

import asyncio
from collections.abc import AsyncIterator

import pytest
from arq.connections import RedisSettings, create_pool
from redis.exceptions import ConnectionError as RedisConnectionError

import app.press.queue as queue
from app import worker


async def read_command(reader: asyncio.StreamReader) -> list[bytes] | None:
    """One RESP command (``*<n>`` then ``$<len>`` bulk strings), or None when the client left."""
    header = await reader.readline()
    if not header:
        return None
    parts = []
    for _ in range(int(header[1:])):
        size = int((await reader.readline())[1:])
        parts.append((await reader.readexactly(size + 2))[:-2])
    return parts


class DroppingRedis:
    """``+PONG`` to PING and ``+OK`` to anything else (redis-py's CLIENT SETINFO handshake). The
    first connection is closed when its second PING arrives, after ``create_pool``'s own ping."""

    def __init__(self) -> None:
        self.connections = 0

    async def handle(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        self.connections += 1
        first, pings = self.connections == 1, 0
        try:
            while (command := await read_command(reader)) is not None:
                if command[0].upper() == b"PING":
                    pings += 1
                    if first and pings == 2:
                        break
                    writer.write(b"+PONG\r\n")
                else:
                    writer.write(b"+OK\r\n")
                await writer.drain()
        except (ConnectionError, asyncio.IncompleteReadError):
            pass
        finally:
            writer.close()


@pytest.fixture
async def server() -> AsyncIterator[tuple[DroppingRedis, int]]:
    fake = DroppingRedis()
    srv = await asyncio.start_server(fake.handle, "127.0.0.1", 0)
    port = srv.sockets[0].getsockname()[1]
    async with srv:
        yield fake, port


def _at(settings: RedisSettings, port: int) -> RedisSettings:
    settings.host, settings.port, settings.ssl = "127.0.0.1", port, False
    settings.username = settings.password = None
    return settings


async def test_worker_reconnects_after_a_drop(server: tuple[DroppingRedis, int]) -> None:
    fake, port = server
    async with asyncio.timeout(10):
        pool = await create_pool(_at(worker.worker_redis_settings("redis://x:6379/0"), port))
        try:
            assert await pool.ping()  # dropped by the server; reconnected and repeated
        finally:
            await pool.aclose()
    assert fake.connections == 2


async def test_api_pool_still_fails_fast(server: tuple[DroppingRedis, int]) -> None:
    """The API keeps no retries: a dead Redis must fall back to in-process telecasts at once."""
    _, port = server
    async with asyncio.timeout(10):
        pool = await create_pool(_at(queue.redis_settings(), port))
        try:
            with pytest.raises(RedisConnectionError):
                await pool.ping()
        finally:
            await pool.aclose()


def test_worker_settings_keep_the_dsn() -> None:
    s = worker.worker_redis_settings("rediss://default:pw@example.upstash.io:6380/2")
    assert (s.host, s.port, s.ssl, s.password, s.database) == (
        "example.upstash.io",
        6380,
        True,
        "pw",
        2,
    )
    assert s.retry is not None and s.retry_on_timeout
    assert s.conn_retries > 0  # a worker started during an outage waits for Redis
    assert worker.WorkerSettings.redis_settings.retry is not None
