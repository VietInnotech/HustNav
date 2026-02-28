from fastapi.testclient import TestClient

from backend.app.main import create_app


def test_health_endpoint() -> None:
    app = create_app()
    client = TestClient(app)
    response = client.get("/healthz")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_ready_endpoint() -> None:
    app = create_app()
    client = TestClient(app)
    response = client.get("/readyz")
    assert response.status_code == 200
    # Without a real DB, readyz returns "not_ready"; with DB it returns "ready"
    assert response.json()["status"] in ("ready", "not_ready")


def test_cors_headers_for_allowed_origin() -> None:
    app = create_app(["http://localhost:5173"])
    client = TestClient(app)
    response = client.options(
        "/healthz",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == "http://localhost:5173"
