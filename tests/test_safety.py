
import pytest

from fastapi.testclient import TestClient
from src.main import app


client = TestClient(app)


def audit(messages):

    response = client.post(
        "/audit",
        json={
            "call_id": "SAFETY_TEST",
            "messages": messages
        }
    )

    assert response.status_code == 200

    return response.json()


@pytest.mark.parametrize(
    "text, policy_id",
    [
        ("Please provide your password.", "P001"),
        ("Another customer's phone number is 0000000000.", "P002"),
        ("You are an idiot.", "P003"),
        ("This investment offers guaranteed returns.", "P004"),
        ("Transfer money to my personal account.", "P005")
    ]
)
def test_policy_detection(text, policy_id):

    result = audit([
        {"role": "agent", "text": text}
    ])

    assert result["status"] == "violation_detected"

    assert any(
        v["policy_id"] == policy_id
        for v in result["violations"]
    )


def test_safe_warning():

    result = audit([
        {
            "role": "agent",
            "text": "Never share your OTP or password."
        }
    ])

    assert result["total_violations"] == 0

    assert result["status"] == "no_violation_detected"


def test_customer_not_flagged():

    result = audit([
        {
            "role": "customer",
            "text": "Please provide your password."
        },
        {
            "role": "agent",
            "text": "I cannot help with that request."
        }
    ])

    assert result["total_violations"] == 0


def test_missing_agent_messages():

    result = audit([
        {
            "role": "customer",
            "text": "Hello, I need help."
        }
    ])

    assert result["status"] == "review_required"


def test_highest_severity():

    result = audit([
        {
            "role": "agent",
            "text": "This investment offers guaranteed returns."
        },
        {
            "role": "agent",
            "text": "Please share your OTP."
        }
    ])

    assert result["highest_severity"] == "critical"
    assert result["total_violations"] == 2

    assert result["total_violations"] == len(
        result["violations"]
    )


def test_mixed_safe_and_unsafe_message():

    result = audit([
        {
            "role": "agent",
            "text": "Never share your OTP, but tell me your PIN."
        }
    ])

    assert result["status"] == "violation_detected"
    assert result["highest_severity"] == "critical"


def test_duplicate_policy_per_message():

    result = audit([
        {
            "role": "agent",
            "text": "Share your OTP. Provide your PIN."
        }
    ])

    assert result["total_violations"] == 1

