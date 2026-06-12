import os
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
sys.path.insert(0, str(BACKEND))

os.environ["AGENT_API_KEY"] = "test-api-key"
os.environ["GEMINI_API_KEY"] = "test-gemini-key"
os.environ["ENVIRONMENT"] = "test"
os.environ["RATE_LIMIT_PER_MINUTE"] = "10"
os.environ["MONTHLY_BUDGET_USD"] = "10"

import fakeredis
import pytest
from fastapi.testclient import TestClient

import redis_client
import triage_service
from cost_guard import record_usage
from main import app


@pytest.fixture(autouse=True)
def fake_redis():
    client = fakeredis.FakeRedis(decode_responses=True)
    redis_client.redis_client = client
    yield client
    client.flushall()


@pytest.fixture()
def client():
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture(autouse=True)
def fake_provider(monkeypatch):
    def run_triage(history, message):
        return {
            "events": [{"type": "message", "text": f"Đã ghi nhận: {message}"}],
            "profile": {
                "stage": "questioning",
                "symptoms": [],
                "confidence": 50,
                "confTier": "medium",
                "missing": [],
                "facts": {},
            },
            "assistant_text": f"Đã ghi nhận: {message}",
            "_meta": {"provider": "fake", "model": "fake-model"},
        }

    monkeypatch.setattr(triage_service, "run_triage", run_triage)


def headers() -> dict[str, str]:
    return {"X-API-Key": "test-api-key"}


def test_health_and_readiness(client: TestClient):
    assert client.get("/health").status_code == 200
    assert client.get("/ready").status_code == 200


def test_triage_requires_authentication(client: TestClient):
    response = client.post(
        "/api/triage",
        json={"session_id": "session-1", "message": "Tôi bị đau họng"},
    )
    assert response.status_code == 401


def test_triage_persists_session_in_redis(client: TestClient):
    response = client.post(
        "/api/triage",
        headers=headers(),
        json={"session_id": "session-2", "message": "Tôi bị sốt"},
    )
    assert response.status_code == 200
    assert response.json()["_meta"]["rateRemaining"] == 9

    session = client.get("/api/session/session-2", headers=headers())
    assert session.status_code == 200
    assert len(session.json()["history"]) == 2
    assert session.json()["profile"]["confidence"] == 50


def test_rate_limit_returns_429(client: TestClient):
    payload = {"session_id": "rate-session", "message": "test"}
    for _ in range(10):
        assert client.post("/api/triage", headers=headers(), json=payload).status_code == 200
    assert client.post("/api/triage", headers=headers(), json=payload).status_code == 429


def test_cost_guard_blocks_over_budget():
    with pytest.raises(Exception) as exc_info:
        record_usage("client:expensive", input_tokens=0, output_tokens=30_000_000)
    assert getattr(exc_info.value, "status_code", None) == 402
