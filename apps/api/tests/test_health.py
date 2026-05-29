from fastapi.testclient import TestClient


def test_health_returns_ok(client: TestClient) -> None:
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_ready_returns_ok_with_working_db(client: TestClient) -> None:
    response = client.get("/ready")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["components"]["database"] == "ok"


def test_ready_returns_503_when_db_broken(client: TestClient) -> None:
    """If the session factory raises, /ready degrades to 503 with a
    diagnostic component map."""

    # Swap in a factory that raises on call — simulates a totally
    # broken DB connection (engine disposed, pool exhausted, etc.).
    class _BrokenFactory:
        def __call__(self):
            raise RuntimeError("DB intentionally broken for test")

    original = client.app.state.session_factory
    client.app.state.session_factory = _BrokenFactory()
    try:
        response = client.get("/ready")
        assert response.status_code == 503
        body = response.json()
        assert body["status"] == "degraded"
        assert "error" in body["components"]["database"]
    finally:
        client.app.state.session_factory = original
