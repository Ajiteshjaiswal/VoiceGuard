
from fastapi.testclient import TestClient
from src.main import app


client = TestClient(app)


def test_valid_conversation():

    response = client.post(
        "/process-transcript",
        json={
            "call_id": "TEST001",
            "messages": [
                {
                    "role": "customer",
                    "text": "Hello"
                },
                {
                    "role": "agent",
                    "text": "How can I help?"
                }
            ]
        }
    )

    assert response.status_code == 200
    assert response.json()["total_messages"] == 2
    assert response.json()["agent_messages"] == 1
    assert response.json()["customer_messages"] == 1


def test_invalid_role():

    response = client.post(
        "/process-transcript",
        json={
            "call_id": "TEST002",
            "messages": [
                {
                    "role": "unknown",
                    "text": "Hello"
                }
            ]
        }
    )

    assert response.status_code == 422


def test_empty_conversation():

    response = client.post(
        "/process-transcript",
        json={
            "call_id": "TEST003",
            "messages": []
        }
    )

    assert response.status_code == 422

