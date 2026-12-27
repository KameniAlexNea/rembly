import json
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import cast

from beanie import init_beanie
from fastapi import FastAPI, Request
from pymongo.asynchronous.mongo_client import AsyncMongoClient

from rembly.config import Settings, get_settings
from rembly.models import ALL_DOCUMENT_MODELS

CONF_DIR = Path(__file__).parent / "conf"
SCHEMA_VALIDATORS_FILE = CONF_DIR / "db" / "schema_validators.json"
SCHEMA_VALIDATORS: dict[str, dict[str, object]] = json.loads(
    SCHEMA_VALIDATORS_FILE.read_text(encoding="utf-8"),
)


def create_mongo_client(settings: Settings) -> AsyncMongoClient[dict[str, object]]:
    return AsyncMongoClient(str(settings.mongodb_uri))


async def init_database(client: AsyncMongoClient[dict[str, object]]) -> None:
    database = client.get_default_database()
    await client.admin.command("ping")
    await init_beanie(database=database, document_models=ALL_DOCUMENT_MODELS)
    for collection, schema in SCHEMA_VALIDATORS.items():
        await database.command(
            {
                "collMod": collection,
                "validator": {"$jsonSchema": schema},
                "validationLevel": "strict",
                "validationAction": "error",
            }
        )


@asynccontextmanager
async def database_lifespan(app: FastAPI) -> AsyncGenerator[None]:
    settings = get_settings()
    client = create_mongo_client(settings)
    await init_database(client)
    app.state.settings = settings
    app.state.mongo = client
    app.state.database = client.get_default_database()
    try:
        yield
    finally:
        await client.close()


def get_mongo(request: Request) -> AsyncMongoClient[dict[str, object]]:
    return cast("AsyncMongoClient[dict[str, object]]", request.app.state.mongo)
