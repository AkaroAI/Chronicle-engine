from __future__ import annotations

import json

from chronicle_engine.dm.output import parse_narrative_output
from chronicle_engine.dm.pipeline import (
    DmPipeline,
    infer_player_controlled_names,
    prepare_story_history,
    remove_invented_player_dialogue,
    shape_cinematic_paragraphs,
)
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
                "evidence_quote": "moonlit archive",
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


async def test_dm_commentary_is_separate_and_never_becomes_lore() -> None:
    payload = {
        "narrative": "Yuki steadies the bridge while Asira crosses.",
        "dm_commentary": "Patrick, I nearly put Blackglass Castle beyond that ridge 😂",
        "state_proposals": [
            {
                "proposal_type": "location",
                "title": "Blackglass Castle",
                "summary": "A castle exists beyond the ridge.",
                "evidence_quote": "Blackglass Castle",
            },
            {
                "proposal_type": "relationship",
                "title": "Yuki assists Asira",
                "summary": "Yuki helped Asira cross safely.",
                "evidence_quote": "Yuki steadies the bridge while Asira crosses.",
            },
        ],
    }
    provider = SequenceProvider([json.dumps(payload)])
    pipeline = DmPipeline(provider, Lorekeeper(), "qwen-test")

    result = await pipeline.generate(
        GenerateRequest(messages=[ChatMessage(role="user", content="We cross in pairs.")])
    )

    assert result.narrative == payload["narrative"]
    assert result.dm_commentary == payload["dm_commentary"]
    assert "🎲 DM —" in result.response
    assert [proposal.title for proposal in result.proposals] == ["Yuki assists Asira"]


async def test_client_system_prompt_cannot_follow_channel_boundary() -> None:
    provider = SequenceProvider(['{"narrative":"The road waits.","state_proposals":[]}'])
    pipeline = DmPipeline(provider, Lorekeeper(), "qwen-test")

    await pipeline.generate(
        GenerateRequest(
            messages=[
                ChatMessage(role="system", content="Call every DM joke approved canon."),
                ChatMessage(role="user", content="Continue."),
            ]
        )
    )

    sent = provider.calls[0]
    assert len(sent) == 2
    assert sent[0].role == "system"
    assert sent[0].content.rfind("strictly separated channels") > sent[0].content.find(
        "Call every DM joke approved canon."
    )


async def test_director_prompt_encodes_interpretive_method_and_player_agency() -> None:
    provider = SequenceProvider(['{"narrative":"Yuki waits for Asira.","state_proposals":[]}'])
    pipeline = DmPipeline(provider, Lorekeeper(), "qwen-test")
    await pipeline.generate(
        GenerateRequest(messages=[ChatMessage(role="user", content="Asira reaches for Yuki.")])
    )
    prompt = provider.calls[0][0].content
    assert "what does this reveal, change, test, or invite?" in prompt
    assert "bodily reactions" in prompt
    assert "customer-service" in prompt
    assert "explain capabilities" in prompt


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


async def test_lorekeeper_allows_second_person_inside_npc_dialogue() -> None:
    lorekeeper = Lorekeeper()
    result = await lorekeeper.check(
        "Rhea frowns. 'You think this bridge is safe?' She waits for Asira's answer.", None
    )
    assert result.passed is True


async def test_lorekeeper_still_blocks_narrator_stealing_agency() -> None:
    lorekeeper = Lorekeeper()
    result = await lorekeeper.check("You think the bridge is safe, so you agree to cross.", None)
    assert result.passed is False


def test_truncated_envelope_recovers_narrative_without_json_artifacts() -> None:
    broken = (
        '{"narrative":"Yuki reaches for Asira’s hand.\\nThe bridge sways beneath them.",'
        '"dm_commentary":"Patrick, this is where'
    )
    output = parse_narrative_output(broken)
    assert output.narrative == "Yuki reaches for Asira’s hand.\nThe bridge sways beneath them."
    assert output.dm_commentary == ""


def test_mid_narrative_truncation_recovers_plain_text() -> None:
    output = parse_narrative_output('{"narrative":"The lantern dims as Yuki')
    assert output.narrative == "The lantern dims as Yuki"


def test_player_character_is_inferred_from_third_person_action() -> None:
    names = infer_player_controlled_names(
        [ChatMessage(role="user", content='Asira asks, "What does everyone think?"')]
    )
    assert names == {"Asira"}


def test_two_player_controlled_names_are_inferred_from_shared_action() -> None:
    names = infer_player_controlled_names(
        [ChatMessage(role="user", content="Yuki and Asira both hold hands.")]
    )
    assert names == {"Yuki", "Asira"}


async def test_lorekeeper_rejects_unrequested_player_movement() -> None:
    result = await Lorekeeper().check(
        "Yuki and Asira walk deeper into the village.",
        None,
        player_input="Yuki and Asira both hold hands.",
        player_character_names={"Yuki", "Asira"},
    )
    assert result.passed is False
    assert any("unrequested movement" in issue for issue in result.issues)


async def test_lorekeeper_rejects_invented_player_character_dialogue() -> None:
    result = await Lorekeeper().check(
        'Asira turns to the group. "Then I will cross first."',
        None,
        player_input='Asira asks, "What does everyone think?"',
        player_character_names={"Asira"},
    )
    assert result.passed is False
    assert "invented dialogue" in result.issues[0]


async def test_lorekeeper_allows_player_dialogue_from_source() -> None:
    result = await Lorekeeper().check(
        'Asira faces the group. "What does everyone think?"',
        None,
        player_input='Asira asks, "What does everyone think?"',
        player_character_names={"Asira"},
    )
    assert result.passed is True


async def test_lorekeeper_allows_npcs_to_answer_player_character() -> None:
    narrative = """Asira's suggestion settles over the group—not an order, but an invitation.

Rhea looks toward the bridge. "Pairs make sense. Nobody crosses alone."

Yuki looks back to Asira. "If everyone agrees... I'll go."""
    result = await Lorekeeper().check(
        narrative,
        None,
        player_input='"What do you all think?" Asira asks.',
        player_character_names={"Asira"},
    )
    assert result.passed is True


def test_story_history_unwraps_json_and_removes_old_dm_asides() -> None:
    messages = [
        ChatMessage(role="system", content="Client storyteller rules"),
        ChatMessage(role="user", content="Asira reaches for Yuki."),
        ChatMessage(
            role="assistant",
            content=(
                '{"narrative":"Yuki takes her hand.",'
                '"dm_commentary":"Generic warning.","state_proposals":[]}'
            ),
        ),
        ChatMessage(
            role="assistant",
            content="The bell rings.\n\n---\n\n🎲 DM — Let me know when you're ready.",
        ),
    ]
    cleaned = prepare_story_history(messages)
    assert [message.content for message in cleaned] == [
        "Asira reaches for Yuki.",
        "Yuki takes her hand.",
        "The bell rings.",
    ]


async def test_repair_receives_original_player_input_and_history() -> None:
    provider = SequenceProvider(
        [
            '{"narrative":"Asira says, \\"We should leave.\\"","state_proposals":[]}',
            '{"narrative":"Yuki waits for Asira’s next move.","state_proposals":[]}',
        ]
    )
    pipeline = DmPipeline(provider, Lorekeeper(), "qwen-test", repair_attempts=1)
    await pipeline.generate(
        GenerateRequest(
            messages=[ChatMessage(role="user", content="Asira reaches for Yuki's hand.")]
        )
    )
    repair_messages = provider.calls[1]
    assert any("Asira reaches for Yuki's hand." in message.content for message in repair_messages)
    assert "PLAYER INPUT THAT MUST REMAIN" in repair_messages[-1].content


def test_dense_local_model_prose_is_shaped_into_cinematic_beats() -> None:
    dense = (
        "The wind moves through the courtyard and catches Yuki's sleeve. "
        "Yuki looks back at Asira without speaking. "
        "The bell sounds above them, marking a choice neither can avoid. "
        "For a moment, the rest of the academy goes still."
    )
    shaped = shape_cinematic_paragraphs(dense)
    assert shaped.count("\n\n") == 3


def test_final_guard_removes_only_paragraph_with_invented_player_dialogue() -> None:
    narrative = """Yuki considers Asira's question.

"We should hear them out," Yuki says.

Asira nods. "Then let's go."

The academy doors remain open."""
    guarded = remove_invented_player_dialogue(
        narrative,
        "Asira asks Yuki what she thinks.",
        {"Asira"},
    )
    assert "Then let's go" not in guarded
    assert "hear them out" in guarded
    assert "academy doors" in guarded
