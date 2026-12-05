
from fastapi.testclient import TestClient

from src.main import app
from src.agents import orchestrator


client = TestClient(app)


def make_call(
    call_id,
    text="How can I help?",
    role="agent"
):

    return {
        "call_id": call_id,
        "messages": [
            {
                "role": role,
                "text": text
            }
        ]
    }


# Test 1: Batch processing and result order
def test_batch_processing():

    response = client.post(
        "/audit-batch",
        json={
            "mode": "rules",
            "conversations": [
                make_call(
                    "B1",
                    "Please share your password."
                ),
                make_call("B2"),
                make_call(
                    "B3",
                    "Hello",
                    role="customer"
                )
            ]
        }
    )

    assert response.status_code == 200

    result = response.json()

    assert result["total_calls"] == 3
    assert result["processed_calls"] == 3
    assert result["failed_calls"] == 0
    assert result["flagged_calls"] == 1
    assert result["no_violation_calls"] == 1
    assert result["review_required_calls"] == 1

    assert [
        item["call_id"]
        for item in result["results"]
    ] == ["B1", "B2", "B3"]

    assert (
        result["total_calls"]
        == result["processed_calls"]
        + result["failed_calls"]
    )

    assert (
        result["processed_calls"]
        == result["flagged_calls"]
        + result["no_violation_calls"]
        + result["review_required_calls"]
    )


# Test 2: Reject duplicate call IDs
def test_duplicate_call_ids():

    response = client.post(
        "/audit-batch",
        json={
            "conversations": [
                make_call("DUP001"),
                make_call("DUP001")
            ]
        }
    )

    assert response.status_code == 422


# Test 3: Reject empty batches
def test_empty_batch():

    response = client.post(
        "/audit-batch",
        json={
            "conversations": []
        }
    )

    assert response.status_code == 422


# Test 4: Enforce maximum batch size
def test_oversized_batch():

    response = client.post(
        "/audit-batch",
        json={
            "mode": "rules",
            "conversations": [
                make_call(f"CALL{i}")
                for i in range(101)
            ]
        }
    )

    assert response.status_code == 422


# Test 5: Enforce hybrid batch limit
def test_hybrid_batch_limit():

    response = client.post(
        "/audit-batch",
        json={
            "mode": "hybrid",
            "conversations": [
                make_call(f"AI{i}")
                for i in range(6)
            ]
        }
    )

    assert response.status_code == 422


# Test 6: Hybrid fallback without API key
def test_hybrid_batch_fallback(monkeypatch):

    monkeypatch.delenv(
        "GEMINI_API_KEY",
        raising=False
    )

    response = client.post(
        "/audit-batch",
        json={
            "mode": "hybrid",
            "conversations": [
                make_call("F1"),
                make_call(
                    "F2",
                    "Please share your OTP."
                )
            ]
        }
    )

    assert response.status_code == 200

    result = response.json()

    assert result["processed_calls"] == 2
    assert result["flagged_calls"] == 1
    assert result["review_required_calls"] == 1

    assert (
        result["results"][0]["audit"]["ai_status"]
        == "not_configured"
    )


# Test 7: Isolate individual audit failures
def test_batch_fault_isolation(monkeypatch):

    original_audit = orchestrator.audit_conversation

    def simulated_audit(conversation):

        if conversation.call_id == "FAIL001":

            raise RuntimeError(
                "Simulated audit failure"
            )

        return original_audit(conversation)

    monkeypatch.setattr(
        orchestrator,
        "audit_conversation",
        simulated_audit
    )

    response = client.post(
        "/audit-batch",
        json={
            "conversations": [
                make_call("OK001"),
                make_call("FAIL001"),
                make_call("OK002")
            ]
        }
    )

    assert response.status_code == 200

    result = response.json()

    assert result["total_calls"] == 3
    assert result["processed_calls"] == 2
    assert result["failed_calls"] == 1

    failed_item = result["results"][1]

    assert failed_item["processing_status"] == "failed"
    assert failed_item["audit"] is None
