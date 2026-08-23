from fastapi.testclient import TestClient

from chronicle_engine.api import create_app
from chronicle_engine.config import Settings


def client() -> TestClient:
    settings = Settings(provider="mock", model="chronicle-test")
    return TestClient(create_app(settings))


def test_health() -> None:
    response = client().get("/health")
    assert response.status_code == 200
    body = response.json()
    assert body["ok"] is True
    assert body["provider"]["provider"] == "mock"


def test_openai_compatible_chat() -> None:
    response = client().post(
        "/v1/chat/completions",
        json={
            "model": "chronicle-test",
            "messages": [{"role": "user", "content": "Asira enters the library."}],
            "temperature": 0.7,
            "stream": False,
        },
    )
    assert response.status_code == 200
    body = response.json()
    assert body["choices"][0]["message"]["role"] == "assistant"
    assert "Asira enters the library" in body["choices"][0]["message"]["content"]


def test_native_generate_keeps_changes_as_proposals() -> None:
    response = client().post(
        "/api/v1/generate",
        json={
            "messages": [{"role": "user", "content": "I open the sealed door."}],
            "campaign": {
                "campaign_id": "test-campaign",
                "campaign_name": "Test Campaign",
                "canon": [{"kind": "location", "text": "The sealed door is beneath the chapel."}],
            },
        },
    )
    assert response.status_code == 200
    body = response.json()
    assert body["provider"] == "mock"
    assert body["proposals"] == []
    assert "lore_check" in body
