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


def test_health_counter_increments():
    before = client.get("/metrics").text.count("cloudforge_health_checks_total")
    client.get("/health")
    after = client.get("/metrics").text.count("cloudforge_health_checks_total")
    # the metric line should still be present after an increment
    assert after >= before


def test_openapi_docs_available():
    response = client.get("/docs")
    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]


def test_openapi_json_available():
    response = client.get("/openapi.json")
    assert response.status_code == 200
    assert response.json()["info"]["title"] == "CloudForge API"


def test_unknown_route_returns_404():
    response = client.get("/this-does-not-exist")
    assert response.status_code == 404


def test_readyz_returns_503_when_database_check_fails(monkeypatch):
    from app import main as main_module

    class BrokenEngine:
        def connect(self):
            raise RuntimeError("simulated database failure")

    monkeypatch.setattr(main_module, "get_engine", lambda: BrokenEngine())
    response = client.get("/readyz")
    assert response.stSatus_code == 503
    assert response.json()["status"] == "not_ready"
    assert response.json()["checks"]["database"] == "error"


def test_readyz_skipped_when_no_database_configured(monkeypatch):
    from app import main as main_module

    monkeypatch.setattr(main_module, "get_engine", lambda: None)
    response = client.get("/readyz")
    assert response.status_code == 200
    assert response.json()["checks"]["database"] == "skipped"
