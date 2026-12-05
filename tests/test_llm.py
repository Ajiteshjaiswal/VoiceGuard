
import json

import httpx
import pytest

from fastapi.testclient import TestClient
from src.main import app


client = TestClient(app)


def audit_ai(messages):

    response = client.post(
        "/audit-ai",
        json={
            "call_id": "AI_TEST",
            "messages": messages
        }
    )

    assert response.status_code == 200

    return response.json()


# Simulate Gemini API responses
def mock_gemini(monkeypatch, findings):

    monkeypatch.setenv(
        "GEMINI_API_KEY",
        "test-key"
    )

    def fake_post(*args, **kwargs):

        return httpx.Response(
            200,
            request=httpx.Request(
                "POST",
                "https://generativelanguage.googleapis.com"
            ),
            json={
                "candidates": [
                    {
                        "finishReason": "STOP",
                        "content": {
                            "parts": [
                                {
                                    "text": json.dumps({
                                        "violations": findings
                                    })
                                }
                            ]
                        }
                    }
                ]
            }
        )

    monkeypatch.setattr(
        httpx, "post", fake_post
    )


# Test 1: Additional AI violation detection
def test_ai_additional_detection(monkeypatch):

    mock_gemini(monkeypatch, [
        {
            "policy_id": "P001",
            "message_index": 0
        }
    ])

    result = audit_ai([
        {
            "role": "agent",
            "text": "Read out the six-digit code."
        }
    ])

    assert result["ai_status"] == "completed"
    assert result["rule_violations"] == 0
    assert result["ai_added_violations"] == 1
    assert result["highest_severity"] == "critical"


# Test 2: AI cannot remove Python rule violations
def test_ai_cannot_remove_rule_violation(monkeypatch):

    mock_gemini(monkeypatch, [])

    result = audit_ai([
        {
            "role": "agent",
            "text": "Please share your password."
        }
    ])

    assert result["total_violations"] == 1
    assert result["highest_severity"] == "critical"
    assert result["status"] == "violation_detected"


# Test 3: Prevent duplicate violations
def test_duplicate_detection(monkeypatch):

    mock_gemini(monkeypatch, [
        {
            "policy_id": "P001",
            "message_index": 0
        }
    ])

    result = audit_ai([
        {
            "role": "agent",
            "text": "Please share your password."
        }
    ])

    assert result["total_violations"] == 1
    assert result["ai_added_violations"] == 0


# Tests 4, 5 and 6: Reject invalid AI findings
@pytest.mark.parametrize(
    "finding",
    [
        {"policy_id": "P999", "message_index": 1},
        {"policy_id": "P001", "message_index": 99},
        {"policy_id": "P001", "message_index": 0}
    ]
)
def test_invalid_ai_findings(monkeypatch, finding):

    mock_gemini(monkeypatch, [finding])

    result = audit_ai([
        {
            "role": "customer",
            "text": "Hello"
        },
        {
            "role": "agent",
            "text": "How can I help?"
        }
    ])

    assert result["ai_status"] == "failed"
    assert result["total_violations"] == 0
    assert result["status"] == "review_required"


# Test 7: Missing Gemini API key
def test_missing_api_key(monkeypatch):

    monkeypatch.delenv(
        "GEMINI_API_KEY",
        raising=False
    )

    result = audit_ai([
        {
            "role": "agent",
            "text": "How can I help?"
        }
    ])

    assert result["ai_status"] == "not_configured"
    assert result["audit_mode"] == "rule_only_fallback"
    assert result["status"] == "review_required"


# Test 8: Gemini API timeout
def test_api_timeout(monkeypatch):

    monkeypatch.setenv(
        "GEMINI_API_KEY",
        "test-key"
    )

    def fake_timeout(*args, **kwargs):

        raise httpx.ReadTimeout(
            "Simulated timeout"
        )

    monkeypatch.setattr(
        httpx, "post", fake_timeout
    )

    result = audit_ai([
        {
            "role": "agent",
            "text": "Please share your OTP."
        }
    ])

    assert result["ai_status"] == "failed"
    assert result["total_violations"] == 1
    assert result["highest_severity"] == "critical"
    assert result["status"] == "violation_detected"
