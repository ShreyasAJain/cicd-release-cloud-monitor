from __future__ import annotations

import os
import tempfile

import pytest
from fastapi.testclient import TestClient

_tmp_db = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
_tmp_db.close()
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp_db.name}"
os.environ["DAILY_BUDGET_USD"] = "10.0"

from app.main import app, classify_metric  # noqa: E402


@pytest.fixture()
def client():
    with TestClient(app) as c:
        yield c


def test_classify_metric():
    assert classify_metric(30.0, 40.0, 2.5) == "ok"
    assert classify_metric(80.0, 40.0, 2.5) == "warning"
    assert classify_metric(95.0, 40.0, 2.5) == "critical"
    assert classify_metric(20.0, 20.0, 12.0) == "critical"


def test_task_and_metric_endpoints(client):
    assert client.get("/health").status_code == 200

    created = client.post(
        "/api/v1/tasks",
        json={
            "title": "Deploy API v1.2",
            "service": "orders-api",
            "version": "v1.2.0",
            "environment": "staging",
            "status": "pending",
        },
    )
    assert created.status_code == 201
    task_id = created.json()["id"]

    patched = client.patch(f"/api/v1/tasks/{task_id}", json={"status": "deployed"})
    assert patched.status_code == 200
    assert patched.json()["status"] == "deployed"

    metric = client.post(
        "/api/v1/metrics",
        json={"service": "orders-api", "cpu_pct": 92.4, "memory_pct": 64.0, "daily_cost_usd": 11.5},
    )
    assert metric.status_code == 201
    assert metric.json()["alert_status"] == "critical"

    ov = client.get("/api/v1/overview").json()
    assert ov["deployed_tasks"] >= 1
    assert ov["critical_alerts"] >= 1
