import asyncio
import os
from collections.abc import AsyncIterator

import httpx
import pytest_asyncio
from fastapi import FastAPI
from pydantic import MongoDsn
from pymongo.asynchronous.mongo_client import AsyncMongoClient
from pymongo.errors import AutoReconnect

from rembly.config import Settings
from rembly.database import init_database
from rembly.main import create_app

TEST_MONGODB_URI = os.environ.get(
    "TEST_MONGODB_URI",
    "mongodb://localhost:27017/rembly_auth_test?directConnection=true",
)


async def init_with_retry(client: AsyncMongoClient[dict[str, object]]) -> None:
    # Remote MongoDB occasionally drops a pooled connection while building indexes
    # on a fresh event loop; a short retry keeps the fixture deterministic.
    for attempt in range(3):
        try:
            await init_database(client)
            return
        except AutoReconnect:
            if attempt == 2:
                raise
            await asyncio.sleep(0.5 * (attempt + 1))


@pytest_asyncio.fixture
async def auth_client() -> AsyncIterator[httpx.AsyncClient]:
    settings = Settings(
        REMBLY_ENV="test",
        MONGODB_URI=MongoDsn(TEST_MONGODB_URI),
        SESSION_SECRET="integration-test-session-secret-32-characters",
        WEB_ORIGIN="http://localhost:3000",
        LLM_MODEL="",
        LLM_API_KEY="",
        LLM_API_BASE="",
    )
    client: AsyncMongoClient[dict[str, object]] = AsyncMongoClient(str(settings.mongodb_uri))
    try:
        await init_with_retry(client)
        database = client.get_default_database()
        await client.drop_database(database.name)
        await init_with_retry(client)
        app: FastAPI = create_app()
        app.state.settings = settings
        app.state.mongo = client
        app.state.database = database
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app),
            base_url="http://test",
        ) as http_client:
            yield http_client
    finally:
        database = client.get_default_database()
        await client.drop_database(database.name)
        await client.close()
