import pytest


@pytest.fixture
def development_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("REMBLY_ENV", "test")
    monkeypatch.setenv("MONGODB_URI", "mongodb://localhost:27017/rembly?replicaSet=rs0")
    monkeypatch.setenv("SESSION_SECRET", "test-only-session-secret-32-characters")
