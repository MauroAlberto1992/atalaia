"""Security hardening: login, sessions, WebSocket origin, password guessing.
Each test fails without the measure it checks."""

import logging

import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from minicop import auth as auth_module
from minicop.api import create_app
from minicop.auth import COOKIE, Auth, ConfigError

PASSWORD = "correct horse battery"
ORIGIN = {"origin": "http://testserver"}


def client() -> TestClient:
    return TestClient(
        create_app(
            ingest=False, zones=[], bathymetry=None, auth=Auth.from_settings(PASSWORD, "0.0.0.0")
        )
    )


def login(c: TestClient, password: str = PASSWORD):
    return c.post("/login", json={"password": password})


def test_without_a_session_the_api_refuses_and_health_says_little():
    with client() as c:
        for path in ["/tracks", "/alerts", "/zones", "/area", "/ships", "/bathymetry"]:
            assert c.get(path).status_code == 401, path
        box = [[36.9, -8.5], [36.9, -8.4], [36.81, -8.45]]
        assert (
            c.post("/zones", json={"name": "X", "kind": "watch", "polygon": box}).status_code == 401
        )
        assert c.delete("/zones/X").status_code == 401
        assert c.get("/health").json() == {"status": "ok"}  # no traffic counters
        assert c.get("/auth/status").json() == {"required": True, "authenticated": False}


def test_login_sets_a_strict_httponly_cookie_and_opens_the_api():
    with client() as c:
        r = login(c)
        assert r.status_code == 200
        cookie = r.headers["set-cookie"].lower()
        assert COOKIE in cookie and "httponly" in cookie and "samesite=strict" in cookie
        assert c.get("/tracks").status_code == 200
        assert "tracks" in c.get("/health").json()
        assert c.get("/auth/status").json()["authenticated"] is True
        c.post("/logout")
        assert c.get("/tracks").status_code == 401


def test_wrong_passwords_are_refused_then_rate_limited_and_never_logged(caplog):
    with client() as c, caplog.at_level(logging.INFO):
        for _ in range(auth_module.MAX_FAILURES):
            assert login(c, "guess-guess-guess").status_code == 401
        assert login(c, "guess-guess-guess").status_code == 429
        assert login(c).status_code == 429  # even the right one, until the window passes
    assert "guess-guess-guess" not in caplog.text and PASSWORD not in caplog.text


def test_live_needs_a_session_and_this_sites_origin():
    with client() as c:
        with pytest.raises(WebSocketDisconnect), c.websocket_connect("/live", headers=ORIGIN) as ws:
            ws.receive_json()  # no session
        login(c)
        evil = {"origin": "http://evil.example"}
        with pytest.raises(WebSocketDisconnect), c.websocket_connect("/live", headers=evil) as ws:
            ws.receive_json()  # session, but another site's page
        with c.websocket_connect("/live", headers=ORIGIN) as ws:
            assert ws.receive_json()["type"] == "snapshot"


def test_no_password_is_only_allowed_on_localhost():
    assert Auth.from_settings(None, "127.0.0.1").enabled is False
    with pytest.raises(ConfigError):
        Auth.from_settings(None, "0.0.0.0")
    with pytest.raises(ConfigError):
        Auth.from_settings("short", "0.0.0.0")


def test_login_off_on_localhost_keeps_everything_working():
    app = create_app(
        ingest=False, zones=[], bathymetry=None, auth=Auth.from_settings(None, "127.0.0.1")
    )
    with TestClient(app) as c:
        assert c.get("/tracks").status_code == 200
        assert c.get("/auth/status").json() == {"required": False, "authenticated": True}
