import pytest
from httpx import AsyncClient


async def _register_admin(client: AsyncClient, email: str = "enhancements@example.com") -> dict:
    resp = await client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "full_name": "SRS Verifier",
            "password": "StrongPassword!123",
            "role": "admin",
        },
    )
    assert resp.status_code == 201
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


@pytest.mark.asyncio
async def test_prometheus_metrics_endpoint(client: AsyncClient):
    # Hit health endpoint first so counter records at least one request
    r = await client.get("/api/v1/health")
    assert r.status_code == 200

    metrics = await client.get("/metrics")
    assert metrics.status_code == 200
    body = metrics.text
    assert "rk_orbit_http_requests_total" in body
    assert "rk_orbit_http_request_duration_seconds" in body


@pytest.mark.asyncio
async def test_ai_conversation_history_persistence_and_rca(client: AsyncClient):
    headers = await _register_admin(client, "ai-history@example.com")

    ask = await client.post(
        "/api/v1/ai/ask",
        headers=headers,
        json={"question": "Run root cause analysis on current failures"},
    )
    assert ask.status_code == 200
    payload = ask.json()
    conv_id = payload["conversation_id"]
    assert "Root Cause Analysis" in payload["answer"]
    assert payload["read_only"] is True
    assert len(payload["sources"]) > 0

    listing = await client.get("/api/v1/ai/conversations", headers=headers)
    assert listing.status_code == 200
    convs = listing.json()
    assert any(c["id"] == conv_id for c in convs)

    detail = await client.get(f"/api/v1/ai/conversations/{conv_id}", headers=headers)
    assert detail.status_code == 200
    msgs = detail.json()["messages"]
    assert len(msgs) == 2
    assert msgs[0]["role"] == "user"
    assert msgs[1]["role"] == "assistant"


@pytest.mark.asyncio
async def test_alert_resolve_with_resolution_note_and_rule_creation(client: AsyncClient):
    headers = await _register_admin(client, "alerts-note@example.com")

    rule = await client.post(
        "/api/v1/monitoring/rules",
        headers=headers,
        json={
            "name": "Test High Memory Rule",
            "metric_name": "memory_percent",
            "operator": ">",
            "threshold": 88.0,
            "severity": "high",
        },
    )
    assert rule.status_code == 201
    assert rule.json()["name"] == "Test High Memory Rule"

    alerts = (await client.get("/api/v1/monitoring/alerts", headers=headers)).json()
    assert len(alerts) > 0
    alert_id = alerts[0]["id"]

    assign = await client.post(
        f"/api/v1/monitoring/alerts/{alert_id}/assign",
        headers=headers,
        json={"assigned_to": "sre-oncall@example.com"},
    )
    assert assign.status_code == 200
    assert assign.json()["assigned_to"] == "sre-oncall@example.com"

    resolve = await client.post(
        f"/api/v1/monitoring/alerts/{alert_id}/resolve",
        headers=headers,
        json={"resolution_note": "Scaled worker pool and verified CPU stabilized."},
    )
    assert resolve.status_code == 200
    data = resolve.json()
    assert data["status"] == "resolved"
    assert data["resolution_note"] == "Scaled worker pool and verified CPU stabilized."
