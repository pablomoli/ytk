from fastapi.testclient import TestClient

from ytk.ui.server import app

EXT = "moz-extension://5f0d2a51-6a6e-4a37-9d7c-0e1f6c0a7b11"


def test_extension_preflight_is_allowed():
    r = TestClient(app).options(
        "/api/ingest",
        headers={
            "Origin": EXT,
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "content-type",
        },
    )
    assert r.status_code == 200
    assert r.headers["access-control-allow-origin"] == EXT


def test_web_page_origin_gets_no_cors_grant():
    r = TestClient(app).options(
        "/api/ingest",
        headers={
            "Origin": "https://example.com",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "content-type",
        },
    )
    assert "access-control-allow-origin" not in r.headers
