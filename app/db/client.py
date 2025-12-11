import asyncio
from typing import Optional

from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorDatabase

from app.core.config import get_settings

_client: Optional[AsyncIOMotorClient] = None
_client_loop: Optional[asyncio.AbstractEventLoop] = None


def get_client() -> AsyncIOMotorClient:
    """Return a Motor client bound to the current event loop.

    Motor clients are not thread/loop-safe; if the loop changes (e.g., between
    pytest event loops and app lifespan), create a new client for that loop.
    """
    global _client, _client_loop
    loop = asyncio.get_running_loop()
    if _client is None or _client_loop is not loop:
        settings = get_settings()
        _client = AsyncIOMotorClient(settings.mongo_uri, io_loop=loop)
        _client_loop = loop
    return _client


def get_master_db() -> AsyncIOMotorDatabase:
    settings = get_settings()
    return get_client()[settings.master_db]


async def close_client() -> None:
    global _client, _client_loop
    if _client is not None:
        _client.close()
        _client = None
        _client_loop = None

