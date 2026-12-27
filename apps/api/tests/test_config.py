from rembly.config import Settings, get_settings


def test_settings_are_read_from_environment(development_environment: None) -> None:
    get_settings.cache_clear()
    settings = get_settings()

    assert settings.environment == "test"
    assert str(settings.mongodb_uri).endswith("/rembly?replicaSet=rs0")
    assert settings.job_poll_seconds == 2


def test_invalid_session_secret_is_rejected() -> None:
    try:
        Settings(SESSION_SECRET="short")
    except ValueError:
        pass
    else:
        raise AssertionError("Expected a short session secret to be rejected")
