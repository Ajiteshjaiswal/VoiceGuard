
from fastapi.testclient import TestClient

from src.main import app
from src.agents import orchestrator
from src.services.audit_store import get_db_path


client = TestClient(app)


def make_conversation(
    call_id,
    text="How can I help?"
):

    return {
        "call_id": call_id,
        "messages": [
            {
                "role": "agent",
                "text": text
            }
        ]
    }


# Test 1: Save and retrieve an audit
def test_audit_storage():

    response = client.post(
        "/audit",
        json=make_conversation(
            "DB_TEST1",
            "Please share your password."
        )
    )

    assert response.status_code == 200
    assert get_db_path().exists()

    history = client.get(
        "/audits",
        params={"call_id": "DB_TEST1"}
    ).json()

    assert history["returned"] == 1

    record = history["records"][0]

    assert record["call_id"] == "DB_TEST1"
    assert record["severity"] == "critical"
    assert record["total_violations"] == 1

    assert record["created_at"]
    assert record["updated_at"]

    assert (
        record["audit"]["violations"][0]["policy_id"]
        == "P001"
    )


# Test 2: Prevent duplicate records
def test_duplicate_storage():

    conversation = make_conversation(
        "DUP_DB",
        "Please share your OTP."
    )

    for _ in range(3):

        response = client.post(
            "/audit",
            json=conversation
        )

        assert response.status_code == 200

    history = client.get("/audits").json()

    assert history["returned"] == 1


# Test 3: Changed transcripts remain distinct
def test_changed_transcript():

    response1 = client.post(
        "/audit",
        json=make_conversation("REVISED")
    )

    response2 = client.post(
        "/audit",
        json=make_conversation(
            "REVISED",
            "Please provide your password."
        )
    )

    assert response1.status_code == 200
    assert response2.status_code == 200

    history = client.get(
        "/audits",
        params={"call_id": "REVISED"}
    ).json()

    assert history["returned"] == 2


# Test 4: Batch storage and statistics
def test_batch_storage():

    response = client.post(
        "/audit-batch",
        json={
            "mode": "rules",
            "conversations": [
                make_conversation(
                    "DB_BATCH1",
                    "Please share your OTP."
                ),
                make_conversation(
                    "DB_BATCH2"
                )
            ]
        }
    )

    assert response.status_code == 200

    statistics = client.get("/stats").json()

    assert statistics["total_audits"] == 2
    assert statistics["flagged_audits"] == 1
    assert statistics["no_violation_audits"] == 1
    assert statistics["critical_audits"] == 1
    assert statistics["total_violations"] == 1
    assert statistics["flagged_percentage"] == 50.0


# Test 5: Store incomplete hybrid audits
def test_hybrid_fallback_storage(monkeypatch):

    monkeypatch.delenv(
        "GEMINI_API_KEY",
        raising=False
    )

    conversation = make_conversation(
        "HYBRID_DB"
    )

    rules = client.post(
        "/audit",
        json=conversation
    )

    hybrid = client.post(
        "/audit-ai",
        json=conversation
    )

    assert rules.status_code == 200
    assert hybrid.status_code == 200

    history = client.get("/audits").json()

    assert history["returned"] == 2

    statistics = client.get("/stats").json()

    assert statistics["total_audits"] == 2
    assert statistics["review_required_audits"] == 1
    assert statistics["incomplete_hybrid_audits"] == 1


# Test 6: Store individual execution failures
def test_failed_audit_storage(monkeypatch):

    def simulated_failure(conversation):

        raise RuntimeError(
            "Simulated execution failure"
        )

    monkeypatch.setattr(
        orchestrator,
        "audit_conversation",
        simulated_failure
    )

    response = client.post(
        "/audit-batch",
        json={
            "conversations": [
                make_conversation("FAILED_DB")
            ]
        }
    )

    assert response.status_code == 200
    assert response.json()["failed_calls"] == 1

    statistics = client.get("/stats").json()

    assert statistics["total_audits"] == 1
    assert statistics["failed_audits"] == 1

    history = client.get("/audits").json()

    assert (
        history["records"][0]["status"]
        == "execution_failed"
    )

    assert history["records"][0]["audit"] is None
