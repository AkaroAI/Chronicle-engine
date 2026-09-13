from fastapi.testclient import TestClient

from chronicle_engine.api import create_app, is_machine_readable_request
from chronicle_engine.config import Settings
from chronicle_engine.schemas import ChatMessage


def client() -> TestClient:
    settings = Settings(_env_file=None, provider="mock", model="chronicle-test")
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


def test_native_generate_uses_server_director_defaults() -> None:
    settings = Settings(
        _env_file=None,
        provider="mock",
        model="chronicle-test",
        director_player_name="Patrick",
        director_dm_commentary="frequent",
    )
    app = create_app(settings)
    assert app.state.pipeline.default_director.player_name == "Patrick"
    assert app.state.pipeline.default_director.dm_commentary == "frequent"


def test_utf8_round_trip_and_v02_config() -> None:
    test_client = client()
    response = test_client.post(
        "/api/v1/generate",
        json={"messages": [{"role": "user", "content": "Caféの扉を開く 🗝️"}]},
    )
    assert response.status_code == 200
    assert "Caféの扉を開く 🗝️" in response.json()["response"]

    config = test_client.get("/api/v1/config").json()
    assert config["output_mode"] == "structured"
    assert config["ollama_context_window"] == 32768
    assert config["ollama_think"] is False
    assert config["ollama_max_output_tokens"] == 768


def test_chronicle_proposal_analyzer_bypasses_story_envelope() -> None:
    messages = [
        ChatMessage(
            role="system",
            content=(
                "You are Chronicle's continuity and canonical-record change detector. "
                "Return ONLY a JSON array."
            ),
        ),
        ChatMessage(role="user", content="LATEST USER MESSAGE: We reached Moonfall."),
    ]
    assert is_machine_readable_request(messages) is True


def test_external_campaign_import_bypasses_story_envelope() -> None:
    messages = [
        ChatMessage(
            role="system",
            content=(
                "You are Chronicle's external campaign migration analyzer. "
                "Return ONLY one JSON object. Never invent missing facts."
            ),
        ),
        ChatMessage(role="user", content="SOURCE RANGE 0-100: Welcome to Moonfall."),
    ]
    assert is_machine_readable_request(messages) is True


def test_normal_story_request_still_uses_director_pipeline() -> None:
    messages = [
        ChatMessage(role="system", content="You are Chronicle's campaign storyteller and GM."),
        ChatMessage(role="user", content="We enter Moonfall."),
    ]
    assert is_machine_readable_request(messages) is False
