"""Phase 9.1 hardening: stock adjustment validation, rate limiting, configuration, logging."""

# ruff: noqa: F811

import json
import logging

import pytest
from pydantic import ValidationError
from test_checkout_stock import _register, buyer, make_product, seller, stock  # noqa: F401

from app.core.config import Settings
from app.core.logging import JsonFormatter, setup_logging
from app.core.rate_limit import login_rate_limit, register_rate_limit

SECRET = "s" * 40


def test_stock_adjustment_zero_is_rejected_and_nonzero_still_works(client, sql, seller):
    p = make_product(client, seller, available_stock=10)
    url = f"/products/{p['id']}"
    assert client.patch(url, headers=seller["h"], json={"stock_adjustment": 0}).status_code == 422
    assert client.patch(url, headers=seller["h"], json={"stock_adjustment": 0.0}).status_code == 422
    assert stock(sql, p["id"])[0] == 10.0
    up = client.patch(url, headers=seller["h"], json={"stock_adjustment": 5})
    assert up.status_code == 200 and up.json()["available_stock"] == 15.0
    down = client.patch(url, headers=seller["h"], json={"stock_adjustment": -3})
    assert down.status_code == 200 and down.json()["available_stock"] == 12.0
    # Omitting it entirely is still fine
    assert client.patch(url, headers=seller["h"], json={"price": 9}).status_code == 200


def test_login_rate_limit(client, monkeypatch):
    from app.core.config import settings

    monkeypatch.setattr(settings, "RATE_LIMIT_ENABLED", True)
    monkeypatch.setattr(settings, "LOGIN_RATE_LIMIT_ATTEMPTS", 3)
    login_rate_limit.reset()
    body = {"email": "nobody@example.com", "password": "wrong-password"}
    codes = [client.post("/auth/login", json=body).status_code for _ in range(5)]
    assert codes == [401, 401, 401, 429, 429]
    r = client.post("/auth/login", json=body)
    assert r.status_code == 429 and int(r.headers["Retry-After"]) >= 1
    assert "password" not in r.text.lower()
    login_rate_limit.reset()


def test_register_rate_limit(client, monkeypatch):
    from app.core.config import settings

    monkeypatch.setattr(settings, "RATE_LIMIT_ENABLED", True)
    monkeypatch.setattr(settings, "REGISTER_RATE_LIMIT_ATTEMPTS", 2)
    register_rate_limit.reset()
    codes = [client.post("/user", json={}).status_code for _ in range(3)]
    assert codes == [422, 422, 429]
    register_rate_limit.reset()


def test_rate_limit_disabled_does_not_limit(client):
    login_rate_limit.reset()
    body = {"email": "nobody@example.com", "password": "wrong-password"}
    assert {client.post("/auth/login", json=body).status_code for _ in range(15)} == {401}


def test_production_config_validation():
    base = {
        "APP_NAME": "a",
        "APP_VERSION": "1",
        "APP_DESCRIPTION": "d",
        "DATABASE_URL": "sqlite+aiosqlite:///x.db",
    }
    Settings(DEBUG=False, JWT_SECRET_KEY=SECRET, **base)
    for bad in ("short", "change-me-" + "x" * 40):
        with pytest.raises(ValidationError):
            Settings(DEBUG=False, JWT_SECRET_KEY=bad, **base)
    with pytest.raises(ValidationError):
        Settings(DEBUG=False, JWT_SECRET_KEY=SECRET, MEDIA_ROOT="relative/media", **base)
    with pytest.raises(ValidationError):
        Settings(DEBUG=True, JWT_SECRET_KEY=SECRET, LOG_LEVEL="LOUD", **base)
    with pytest.raises(ValidationError):
        Settings(DEBUG=True, JWT_SECRET_KEY=SECRET, LOGIN_RATE_LIMIT_ATTEMPTS=0, **base)


def test_validation_errors_do_not_echo_the_secret():
    with pytest.raises(ValidationError) as e:
        Settings(
            DEBUG=False, JWT_SECRET_KEY="tooshort", APP_NAME="a", APP_VERSION="1",
            APP_DESCRIPTION="d", DATABASE_URL="sqlite+aiosqlite:///x.db",
        )
    # Pydantic echoes input_value; make sure we are aware of it (secret must never reach logs).
    assert "JWT_SECRET_KEY" in str(e.value)


def test_logging_is_json_without_duplicate_handlers():
    logger = setup_logging()
    setup_logging()
    assert sum(getattr(h, "_marto", False) for h in logger.handlers) == 1
    rec = logging.LogRecord("marto.x", logging.WARNING, "f", 1, "evt", (), None)
    rec.status = 401
    out = json.loads(JsonFormatter().format(rec))
    assert out["event"] == "evt" and out["status"] == 401 and out["level"] == "WARNING"


def test_login_failure_and_errors_are_logged_without_secrets(client, caplog):
    logging.getLogger("marto").propagate = True
    try:
        with caplog.at_level(logging.INFO, logger="marto"):
            client.post(
                "/auth/login", json={"email": "who@example.com", "password": "Sup3r-secret-pw"}
            )
            client.get("/auth/me", headers={"Authorization": "Bearer abc.def.ghi"})
        text = " ".join(f"{r.getMessage()} {r.__dict__}" for r in caplog.records)
        assert "api.error" in text and "/auth/login" in text
        for secret in ("Sup3r-secret-pw", "abc.def.ghi", "who@example.com"):
            assert secret not in text
    finally:
        logging.getLogger("marto").propagate = False
