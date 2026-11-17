from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health_returns_200():
    response = client.get("/health")
    assert response.status_code == 200


def test_health_returns_expected_json():
    response = client.get("/health")
    assert response.json() == {
        "status": "healthy",
        "service": "cloudforge",
        "version": "1.0.0",
    }


def test_readyz_returns_200_when_checks_pass():
    response = client.get("/readyz")
    assert response.status_code == 200
    assert response.json()["status"] == "ready"


def test_readyz_includes_checks_object():
    response = client.get("/readyz")
    body = response.json()
    assert "checks" in body
    assert "database" in body["checks"]


def test_metrics_exposes_health_counter():
    client.get("/health")
    response = client.get("/metrics")
    assert response.status_code == 200
    assert "cloudforge_health_checks_total" in response.text


def test_metrics_content_type_is_prometheus():
    response = client.get("/metrics")
    assert response.headers["content-type"].startswith("text/plain")
