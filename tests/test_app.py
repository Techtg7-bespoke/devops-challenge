import pytest

from app import main
from app.main import create_app


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setenv("API_TOKEN", "test-token")
    return create_app().test_client()


def test_index(client):
    res = client.get("/")
    assert res.status_code == 200
    assert res.get_json()["name"] == "pingboard"


def test_healthz(client):
    res = client.get("/healthz")
    assert res.status_code == 200
    assert res.get_json() == {"status": "ok"}


def test_checks_with_token(client):
    res = client.get(
        "/api/checks",
        headers={"Authorization": "Bearer test-token"},
    )
    assert res.status_code == 200
    assert len(res.get_json()["checks"]) == 4


def test_checks_without_token(client):
    res = client.get("/api/checks")
    assert res.status_code == 401


def test_checks_with_wrong_token(client):
    res = client.get(
        "/api/checks",
        headers={"Authorization": "Bearer nope"},
    )
    assert res.status_code == 401


def test_checks_without_configured_token(client, monkeypatch):
    monkeypatch.delenv("API_TOKEN", raising=False)

    res = client.get(
        "/api/checks",
        headers={"Authorization": "Bearer test-token"},
    )

    assert res.status_code == 401


@pytest.mark.parametrize(
    "authorization",
    [
        "Bearer",
        "Basic test-token",
        "Bearer ",
        "test-token",
    ],
)
def test_checks_with_malformed_token(client, authorization):
    res = client.get(
        "/api/checks",
        headers={"Authorization": authorization},
    )
    assert res.status_code == 401


def test_index_configuration(client, monkeypatch):
    monkeypatch.setenv("APP_VERSION", "1.0.0")
    monkeypatch.setenv("APP_ENV", "production")

    res = client.get("/")

    assert res.status_code == 200
    assert res.get_json() == {
        "name": "pingboard",
        "version": "1.0.0",
        "env": "production",
    }


def test_readiness_during_startup(client, monkeypatch):
    monkeypatch.setenv("STARTUP_DELAY_SECONDS", "10")
    monkeypatch.setattr(main, "STARTED_AT", 100.0)
    monkeypatch.setattr(main.time, "monotonic", lambda: 105.0)

    res = client.get("/readyz")

    assert res.status_code == 503
    assert res.get_json() == {"status": "starting"}


def test_readiness_after_startup(client, monkeypatch):
    monkeypatch.setenv("STARTUP_DELAY_SECONDS", "10")
    monkeypatch.setattr(main, "STARTED_AT", 100.0)
    monkeypatch.setattr(main.time, "monotonic", lambda: 110.0)

    res = client.get("/readyz")

    assert res.status_code == 200
    assert res.get_json() == {"status": "ready"}


def test_liveness_during_startup(client, monkeypatch):
    monkeypatch.setenv("STARTUP_DELAY_SECONDS", "10")
    monkeypatch.setattr(main, "STARTED_AT", 100.0)
    monkeypatch.setattr(main.time, "monotonic", lambda: 105.0)

    res = client.get("/healthz")

    assert res.status_code == 200
    assert res.get_json() == {"status": "ok"}


def test_readiness_without_startup_delay(client, monkeypatch):
    monkeypatch.delenv("STARTUP_DELAY_SECONDS", raising=False)

    res = client.get("/readyz")

    assert res.status_code == 200
    assert res.get_json() == {"status": "ready"}
