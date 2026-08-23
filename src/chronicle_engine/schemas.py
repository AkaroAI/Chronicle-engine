from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator

from chronicle_engine.text import normalize_utf8


Role = Literal["system", "user", "assistant", "tool"]
ProposalType = Literal[
    "memory",
    "character",
    "relationship",
    "location",
    "quest",
    "timeline",
    "faction",
    "world_state",
]


class ChatMessage(BaseModel):
    role: Role
    content: str

    @field_validator("content")
    @classmethod
    def normalize_content(cls, value: str) -> str:
        return normalize_utf8(value)


class CampaignFact(BaseModel):
    id: str | None = None
    kind: str
    text: str
    source_id: str | None = None
    confidence: float = Field(default=1.0, ge=0.0, le=1.0)


class CharacterContext(BaseModel):
    id: str | None = None
    name: str
    description: str = ""
    goals: list[str] = Field(default_factory=list)
    known_facts: list[str] = Field(default_factory=list)
    secrets: list[str] = Field(default_factory=list)
    relationships: dict[str, str] = Field(default_factory=dict)


class CampaignContext(BaseModel):
    campaign_id: str
    campaign_name: str = ""
    current_scene: str = ""
    active_location: str = ""
    canon: list[CampaignFact] = Field(default_factory=list)
    memories: list[CampaignFact] = Field(default_factory=list)
    characters: list[CharacterContext] = Field(default_factory=list)
    unresolved_threads: list[str] = Field(default_factory=list)


class CanonProposal(BaseModel):
    proposal_type: ProposalType
    title: str
    summary: str
    payload: dict[str, Any] = Field(default_factory=dict)
    confidence: float = Field(default=0.5, ge=0.0, le=1.0)
    requires_review: bool = True
    source_message_ids: list[str] = Field(default_factory=list)


class GenerateRequest(BaseModel):
    messages: list[ChatMessage]
    campaign: CampaignContext | None = None
    system_prompt: str = ""
    temperature: float = Field(default=0.7, ge=0.0, le=1.5)


class LoreCheck(BaseModel):
    passed: bool = True
    confidence: float = Field(default=1.0, ge=0.0, le=1.0)
    issues: list[str] = Field(default_factory=list)
    repaired: bool = False
    repair_attempts: int = Field(default=0, ge=0)


class NarrativeOutput(BaseModel):
    """The model-facing envelope. Proposals remain inert until Chronicle approves them."""

    narrative: str
    state_proposals: list[CanonProposal] = Field(default_factory=list)

    @field_validator("narrative")
    @classmethod
    def normalize_narrative(cls, value: str) -> str:
        return normalize_utf8(value)


class GenerateResponse(BaseModel):
    response: str
    proposals: list[CanonProposal] = Field(default_factory=list)
    lore_check: LoreCheck = Field(default_factory=LoreCheck)
    provider: str
    model: str
