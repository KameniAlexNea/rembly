from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI
from fastapi.testclient import TestClient

from rembly.main import create_app


class FakeAdmin:
    async def command(self, command: str) -> dict[str, int]:
        assert command == "ping"
        return {"ok": 1}


class FakeMongo:
    admin = FakeAdmin()


@asynccontextmanager
async def fake_lifespan(app: FastAPI) -> Any:
    app.state.mongo = FakeMongo()
    yield


def test_liveness_and_readiness_endpoints(monkeypatch: Any) -> None:
    monkeypatch.setattr("rembly.database.database_lifespan", fake_lifespan)
    app = create_app()
    app.router.lifespan_context = fake_lifespan

    with TestClient(app) as client:
        assert client.get("/livez").json() == {"status": "ok"}
        response = client.get("/readyz")

    assert response.status_code == 200
    assert response.json()["status"] == "ok"
    assert response.json()["database"] == "ok"
