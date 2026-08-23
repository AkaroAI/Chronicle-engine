from __future__ import annotations

import json

from chronicle_engine.dm.pipeline import DmPipeline
from chronicle_engine.lorekeeper.service import Lorekeeper
from chronicle_engine.providers.base import ModelProvider, ProviderResult
from chronicle_engine.schemas import ChatMessage, GenerateRequest


class SequenceProvider(ModelProvider):
    id = "sequence"

    def __init__(self, responses: list[str]) -> None:
        self.responses = responses
        self.calls: list[list[ChatMessage]] = []

    async def generate(
        self, *, messages: list[ChatMessage], model: str, temperature: float
    ) -> ProviderResult:
        self.calls.append(messages)
        return ProviderResult(text=self.responses.pop(0), model=model)


async def test_structured_narrative_and_proposals_are_parsed() -> None:
    payload = {
        "narrative": "The door opens onto the moonlit archive.",
        "state_proposals": [
            {
                "proposal_type": "location",
                "title": "Archive discovered",
                "summary": "The party found the hidden archive.",
                "confidence": 0.9,
                "requires_review": True,
            }
        ],
    }
    provider = SequenceProvider([json.dumps(payload)])
    pipeline = DmPipeline(provider, Lorekeeper(), "qwen-test")

    result = await pipeline.generate(
        GenerateRequest(messages=[ChatMessage(role="user", content="I open the door.")])
    )

    assert result.response == payload["narrative"]
    assert result.proposals[0].title == "Archive discovered"
    assert result.proposals[0].requires_review is True


async def test_lorekeeper_repairs_player_agency_once() -> None:
    provider = SequenceProvider(
        [
            '{"narrative":"You decide to surrender.","state_proposals":[]}',
            json.dumps(
                {
                    "narrative": "The guard lowers her blade and waits. What do you do?",
                    "state_proposals": [],
                }
            ),
        ]
    )
    pipeline = DmPipeline(provider, Lorekeeper(), "qwen-test", repair_attempts=1)

    result = await pipeline.generate(
        GenerateRequest(messages=[ChatMessage(role="user", content="The guard approaches.")])
    )

    assert result.lore_check.passed is True
    assert result.lore_check.repaired is True
    assert result.lore_check.repair_attempts == 1
    assert len(provider.calls) == 2
    assert "Possible player-agency violation" in provider.calls[1][-1].content


async def test_plain_text_and_unicode_remain_compatible() -> None:
    provider = SequenceProvider(["Café — 星が輝く。"])
    pipeline = DmPipeline(provider, Lorekeeper(), "qwen-test")
    result = await pipeline.generate(
        GenerateRequest(messages=[ChatMessage(role="user", content="続けて")])
    )
    assert result.response == "Café — 星が輝く。"
    assert result.proposals == []
