import pytest
from fastapi.testclient import TestClient
from src import main


@pytest.fixture
def public_client(monkeypatch):
    monkeypatch.setenv("VOICEGUARD_PUBLIC_DEMO", "1")
    with main._public_lock:
        main._public_requests.clear()
    with TestClient(main.app) as client:
        yield client
    with main._public_lock:
        main._public_requests.clear()


def conversation(call_id="DEMO_TEST", text="How can I help?"):
    return {"call_id": call_id, "messages": [{"role": "agent", "text": text}]}


def test_public_rules_audit(public_client):
    response = public_client.post("/audit", json=conversation(text="Please share your OTP."))
    assert response.status_code == 200
    assert response.json()["total_violations"] == 1


def test_public_single_hybrid_disabled(public_client):
    assert public_client.post("/audit-ai", json=conversation()).status_code == 403


def test_public_batch_hybrid_disabled(public_client):
    response = public_client.post("/audit-batch", json={"mode": "hybrid", "conversations": [conversation()]})
    assert response.status_code == 403


def test_public_batch_limit(public_client):
    response = public_client.post("/audit-batch", json={"mode": "rules", "conversations": [conversation(str(i)) for i in range(6)]})
    assert response.status_code == 422


def test_public_message_count(public_client):
    payload = conversation()
    payload["messages"] *= 21
    assert public_client.post("/audit", json=payload).status_code == 422


def test_public_message_length(public_client):
    assert public_client.post("/audit", json=conversation(text="x" * 1001)).status_code == 422


def test_public_body_limit(public_client):
    response = public_client.post("/audit", content=b"x" * (1024 * 1024 + 1), headers={"Content-Type": "application/json"})
    assert response.status_code == 413


def test_public_rate_limit(public_client):
    for _ in range(30):
        assert public_client.post("/process-transcript", json=conversation()).status_code == 200
    response = public_client.post("/process-transcript", json=conversation())
    assert response.status_code == 429
    assert public_client.get("/health").status_code == 200
