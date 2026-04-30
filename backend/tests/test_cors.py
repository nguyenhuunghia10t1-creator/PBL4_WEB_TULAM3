"""Tests for FastAPI CORS middleware in app.main.

HTTP behaviour tests use a synthetic app so no InfluxDB or Modbus setup is
required.  Module-level tests verify that app.main._cors_origins is derived
from the CORS_ALLOWED_ORIGINS environment variable.
"""
from __future__ import annotations

import importlib
import sys

import pytest
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from starlette.testclient import TestClient


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_cors_app(origins: list[str]) -> FastAPI:
    """Minimal FastAPI app with CORSMiddleware — no lifespan dependencies."""
    test_app = FastAPI()
    test_app.add_middleware(
        CORSMiddleware,
        allow_origins=origins,
        allow_methods=["GET"],
        allow_headers=["*"],
    )

    @test_app.get("/ping")
    def ping():
        return {"ok": True}

    return test_app


def _fresh_main(monkeypatch: pytest.MonkeyPatch):
    """Re-import app.main so module-level _cors_origins is re-evaluated."""
    sys.modules.pop("app.main", None)
    return importlib.import_module("app.main")


# ---------------------------------------------------------------------------
# CORS HTTP behaviour (synthetic app — no external deps)
# ---------------------------------------------------------------------------

class TestCORSHTTP:
    def test_allowed_origin_returns_acao_header(self) -> None:
        client = TestClient(_make_cors_app(["http://localhost:3000"]))
        resp = client.get("/ping", headers={"Origin": "http://localhost:3000"})
        assert resp.status_code == 200
        assert resp.headers.get("access-control-allow-origin") == "http://localhost:3000"

    def test_disallowed_origin_no_acao_header(self) -> None:
        client = TestClient(_make_cors_app(["http://localhost:3000"]))
        resp = client.get("/ping", headers={"Origin": "http://evil.example.com"})
        assert resp.status_code == 200
        assert "access-control-allow-origin" not in resp.headers

    def test_preflight_allowed_origin(self) -> None:
        client = TestClient(_make_cors_app(["http://localhost:3000"]))
        resp = client.options(
            "/ping",
            headers={
                "Origin": "http://localhost:3000",
                "Access-Control-Request-Method": "GET",
            },
        )
        assert resp.status_code == 200
        assert resp.headers.get("access-control-allow-origin") == "http://localhost:3000"

    def test_multiple_origins_each_allowed(self) -> None:
        origins = ["http://localhost:3000", "http://localhost:5173"]
        client = TestClient(_make_cors_app(origins))
        for origin in origins:
            resp = client.get("/ping", headers={"Origin": origin})
            assert resp.headers.get("access-control-allow-origin") == origin

    def test_no_origin_header_request_passes(self) -> None:
        """Non-browser requests without Origin must still get a 200."""
        client = TestClient(_make_cors_app(["http://localhost:3000"]))
        resp = client.get("/ping")
        assert resp.status_code == 200


# ---------------------------------------------------------------------------
# app.main module-level _cors_origins env-var parsing
# ---------------------------------------------------------------------------

class TestCORSEnvParsing:
    def test_default_is_localhost_3000(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.delenv("CORS_ALLOWED_ORIGINS", raising=False)
        m = _fresh_main(monkeypatch)
        assert m._cors_origins == ["http://localhost:3000"]

    def test_single_origin_from_env(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv("CORS_ALLOWED_ORIGINS", "http://example.com")
        m = _fresh_main(monkeypatch)
        assert m._cors_origins == ["http://example.com"]

    def test_comma_separated_origins(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv(
            "CORS_ALLOWED_ORIGINS", "http://localhost:3000,http://localhost:5173"
        )
        m = _fresh_main(monkeypatch)
        assert set(m._cors_origins) == {"http://localhost:3000", "http://localhost:5173"}

    def test_whitespace_stripped(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv(
            "CORS_ALLOWED_ORIGINS", " http://localhost:3000 , http://localhost:5173 "
        )
        m = _fresh_main(monkeypatch)
        assert "http://localhost:3000" in m._cors_origins
        assert "http://localhost:5173" in m._cors_origins

    def test_main_app_has_cors_middleware(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.delenv("CORS_ALLOWED_ORIGINS", raising=False)
        m = _fresh_main(monkeypatch)
        mw_classes = {mw.cls for mw in m.app.user_middleware}
        assert CORSMiddleware in mw_classes
