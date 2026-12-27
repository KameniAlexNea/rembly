from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from typing import cast

from beanie import init_beanie
from fastapi import FastAPI, Request
from pymongo.asynchronous.mongo_client import AsyncMongoClient

from rembly.config import Settings, get_settings
from rembly.models import ALL_DOCUMENT_MODELS

SCHEMA_VALIDATORS: dict[str, dict[str, object]] = {
    "organizations": {
        "bsonType": "object",
        "required": ["orgId", "schemaVersion", "siren", "domain", "name", "active"],
        "properties": {
            "orgId": {"bsonType": "objectId"},
            "schemaVersion": {"bsonType": "int", "minimum": 1},
            "siren": {"bsonType": "string", "pattern": "^[0-9]{9}$"},
            "domain": {"bsonType": "string", "minLength": 3, "maxLength": 253},
            "name": {"bsonType": "string", "minLength": 1},
            "country": {"bsonType": "string", "pattern": "^[A-Z]{2}$"},
            "defaultCurrency": {"bsonType": "string", "pattern": "^[A-Z]{3}$"},
            "allowForeignCurrency": {"bsonType": "bool"},
            "allowInternationalExpenses": {"bsonType": "bool"},
            "llmModel": {"bsonType": "string"},
            "llmApiKey": {"bsonType": ["string", "null"]},
            "llmApiBase": {"bsonType": ["string", "null"]},
            "active": {"bsonType": "bool"},
        },
    },
    "users": {
        "bsonType": "object",
        "required": ["orgId", "schemaVersion", "email", "passwordHash", "roles", "active"],
        "properties": {
            "orgId": {"bsonType": "objectId"},
            "schemaVersion": {"bsonType": "int", "minimum": 1},
            "email": {"bsonType": "string", "minLength": 3},
            "passwordHash": {"bsonType": "string", "minLength": 20},
            "roles": {
                "bsonType": "array",
                "minItems": 1,
                "items": {"enum": ["employee", "reviewer", "manager", "finance", "admin"]},
            },
            "spendingLimit": {"bsonType": ["decimal", "null"]},
            "spendingPeriodDays": {"bsonType": ["int", "null"], "minimum": 1, "maximum": 366},
            "allowedCategoryIds": {"bsonType": ["array", "null"]},
            "allowForeignCurrency": {"bsonType": ["bool", "null"]},
            "allowInternationalExpenses": {"bsonType": ["bool", "null"]},
            "active": {"bsonType": "bool"},
        },
    },
    "teams": {
        "bsonType": "object",
        "required": ["orgId", "schemaVersion", "name", "memberIds", "managerIds", "active"],
        "properties": {
            "orgId": {"bsonType": "objectId"},
            "schemaVersion": {"bsonType": "int", "minimum": 1},
            "name": {"bsonType": "string", "minLength": 1},
            "memberIds": {"bsonType": "array"},
            "managerIds": {"bsonType": "array"},
            "active": {"bsonType": "bool"},
        },
    },
    "auth_sessions": {
        "bsonType": "object",
        "required": ["orgId", "schemaVersion", "userId", "sessionHash", "expiresAt"],
        "properties": {
            "orgId": {"bsonType": "objectId"},
            "schemaVersion": {"bsonType": "int", "minimum": 1},
            "userId": {"bsonType": "objectId"},
            "sessionHash": {"bsonType": "string", "minLength": 64, "maxLength": 64},
            "expiresAt": {"bsonType": "date"},
        },
    },
    "login_attempts": {
        "bsonType": "object",
        "required": ["orgId", "schemaVersion", "attemptKey", "count", "windowExpiresAt"],
        "properties": {
            "orgId": {"bsonType": "objectId"},
            "schemaVersion": {"bsonType": "int", "minimum": 1},
            "attemptKey": {"bsonType": "string", "minLength": 64, "maxLength": 64},
            "count": {"bsonType": "int", "minimum": 1},
            "windowExpiresAt": {"bsonType": "date"},
        },
    },
    "categories": {
        "bsonType": "object",
        "required": ["orgId", "schemaVersion", "name", "requiresReceipt", "active"],
        "properties": {
            "orgId": {"bsonType": "objectId"},
            "schemaVersion": {"bsonType": "int", "minimum": 1},
            "name": {"bsonType": "string", "minLength": 1},
            "description": {"bsonType": "string"},
            "requiresReceipt": {"bsonType": "bool"},
            "maxAmount": {"bsonType": ["decimal", "null"]},
            "periodMaxAmount": {"bsonType": ["decimal", "null"]},
            "periodDays": {"bsonType": ["int", "null"], "minimum": 1, "maximum": 366},
            "active": {"bsonType": "bool"},
        },
    },
    "expenses": {
        "bsonType": "object",
        "required": [
            "orgId",
            "schemaVersion",
            "ownerId",
            "title",
            "date",
            "categoryId",
            "amount",
            "currency",
            "status",
        ],
        "properties": {
            "orgId": {"bsonType": "objectId"},
            "schemaVersion": {"bsonType": "int", "minimum": 1},
            "ownerId": {"bsonType": "objectId"},
            "reportId": {"bsonType": ["objectId", "null"]},
            "title": {"bsonType": "string", "minLength": 1},
            "date": {"bsonType": "date"},
            "categoryId": {"bsonType": "objectId"},
            "amount": {"bsonType": "decimal"},
            "currency": {"bsonType": "string", "pattern": "^[A-Z]{3}$"},
            "description": {"bsonType": "string"},
            "country": {"bsonType": ["string", "null"]},
            "budgetId": {"bsonType": ["objectId", "null"]},
            "mileageRateId": {"bsonType": ["objectId", "null"]},
            "mileageRate": {"bsonType": ["decimal", "null"]},
            "distanceKm": {"bsonType": ["decimal", "null"]},
            "status": {
                "enum": ["draft", "submitted", "approved", "rejected", "reimbursed"],
            },
        },
    },
    "mileage_rates": {
        "bsonType": "object",
        "required": ["orgId", "schemaVersion", "name", "ratePerKm", "active"],
        "properties": {
            "orgId": {"bsonType": "objectId"},
            "schemaVersion": {"bsonType": "int", "minimum": 1},
            "name": {"bsonType": "string", "minLength": 1},
            "ratePerKm": {"bsonType": "decimal"},
            "active": {"bsonType": "bool"},
        },
    },
    "budgets": {
        "bsonType": "object",
        "required": [
            "orgId",
            "schemaVersion",
            "ownerId",
            "title",
            "amount",
            "currency",
            "status",
        ],
        "properties": {
            "orgId": {"bsonType": "objectId"},
            "schemaVersion": {"bsonType": "int", "minimum": 1},
            "ownerId": {"bsonType": "objectId"},
            "title": {"bsonType": "string", "minLength": 1},
            "purpose": {"bsonType": "string"},
            "amount": {"bsonType": "decimal"},
            "currency": {"bsonType": "string", "pattern": "^[A-Z]{3}$"},
            "status": {"enum": ["pending", "approved", "rejected"]},
            "decidedAt": {"bsonType": ["date", "null"]},
            "decidedBy": {"bsonType": ["objectId", "null"]},
            "decisionNote": {"bsonType": "string"},
        },
    },
    "receipts": {
        "bsonType": "object",
        "required": [
            "orgId",
            "schemaVersion",
            "ownerId",
            "filename",
            "contentType",
            "size",
            "sha256",
            "gridfsId",
        ],
        "properties": {
            "orgId": {"bsonType": "objectId"},
            "schemaVersion": {"bsonType": "int", "minimum": 1},
            "ownerId": {"bsonType": "objectId"},
            "filename": {"bsonType": "string", "minLength": 1},
            "contentType": {"enum": ["application/pdf", "image/png", "image/jpeg"]},
            "size": {"bsonType": "int", "minimum": 1},
            "sha256": {"bsonType": "string", "minLength": 64, "maxLength": 64},
            "gridfsId": {"bsonType": "objectId"},
        },
    },
    "expense_reports": {
        "bsonType": "object",
        "required": ["orgId", "schemaVersion", "ownerId", "title", "status"],
        "properties": {
            "orgId": {"bsonType": "objectId"},
            "schemaVersion": {"bsonType": "int", "minimum": 1},
            "ownerId": {"bsonType": "objectId"},
            "title": {"bsonType": "string", "minLength": 1},
            "description": {"bsonType": "string"},
            "periodStart": {"bsonType": ["date", "null"]},
            "periodEnd": {"bsonType": ["date", "null"]},
            "status": {
                "enum": ["draft", "submitted", "approved", "rejected", "reimbursed"],
            },
            "validatorId": {"bsonType": ["objectId", "null"]},
            "decisionNote": {"bsonType": "string"},
            "events": {"bsonType": "array"},
        },
    },
}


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
