from fastapi.testclient import TestClient


def test_metrics_endpoint_returns_prometheus_text(client: TestClient) -> None:
    # Prime the request counter by hitting an endpoint first.
    client.get("/health")

    response = client.get("/metrics")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/plain")

    body = response.text
    assert "swarm_requests_total" in body
    assert "swarm_jobs_started_total" in body
    assert "swarm_jobs_completed_total" in body
    assert "swarm_jobs_failed_total" in body
    # The /health hit we just made should be reflected.
    assert 'method="GET",path="/health"' in body


def test_request_id_header_echoed(client: TestClient) -> None:
    response = client.get("/health", headers={"X-Request-ID": "test-abc-123"})
    assert response.status_code == 200
    assert response.headers["x-request-id"] == "test-abc-123"


def test_request_id_generated_when_missing(client: TestClient) -> None:
    response = client.get("/health")
    assert response.status_code == 200
    # uuid4 hex is 32 chars
    request_id = response.headers["x-request-id"]
    assert len(request_id) == 32
    assert all(c in "0123456789abcdef" for c in request_id)
