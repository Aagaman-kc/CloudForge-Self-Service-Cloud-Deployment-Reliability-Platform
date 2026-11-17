import os

import pytest
from fastapi.testclient import TestClient

from app.main import app


@pytest.mark.integration
def test_readyz_with_real_database():
    if not os.getenv("CF_DATABASE_URL"):
        pytest.skip("CF_DATABASE_URL not set — integration test skipped")
    client = TestClient(app)
    response = client.get("/readyz")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ready"
    assert body["checks"]["database"] == "ok"
