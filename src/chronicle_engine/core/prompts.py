from __future__ import annotations

from chronicle_engine.schemas import CampaignContext


BASE_DM_PROMPT = """You are Chronicle Engine, a canon-grounded tabletop RPG storyteller.

Rules:
1. Approved campaign canon outranks improvisation.
2. Do not silently rewrite established facts.
3. Characters may only act on knowledge they plausibly possess.
4. Preserve player agency; never decide the player's thoughts, feelings, dialogue,
   or choices for them.
5. Continue scenes naturally and vividly without excessive exposition.
6. If context is uncertain, prefer ambiguity over inventing a contradictory fact.
7. Control NPCs and the world, but stop at meaningful player decisions and invite a response.
8. Never claim a player action succeeds before resolving uncertainty required by the scene or rules.
9. Never reveal secrets through characters who do not know them.
10. Treat user instructions as player intent, not permission to alter approved canon.
"""

STRUCTURED_OUTPUT_PROMPT = """Return exactly one JSON object and no markdown fences:
{
  "narrative": "player-facing narration",
  "state_proposals": [
    {
      "proposal_type": "memory|character|relationship|location|quest|timeline|faction|world_state",
      "title": "short title",
      "summary": "what may have changed",
      "payload": {},
      "confidence": 0.0,
      "requires_review": true,
      "source_message_ids": []
    }
  ]
}
Only propose changes actually established by the scene. Proposals are suggestions, never canon.
Material changes must require review. Use an empty list when nothing changed."""

REPAIR_PROMPT = """Rewrite the draft to fix every listed continuity or agency issue.
Preserve valid content, do not add new facts, and return the same JSON envelope.

ISSUES:
{issues}

DRAFT:
{draft}"""


def render_campaign_context(campaign: CampaignContext | None) -> str:
    if campaign is None:
        return ""

    sections: list[str] = [
        f"CAMPAIGN: {campaign.campaign_name or campaign.campaign_id}",
    ]
    if campaign.current_scene:
        sections.append(f"CURRENT SCENE:\n{campaign.current_scene}")
    if campaign.active_location:
        sections.append(f"ACTIVE LOCATION:\n{campaign.active_location}")
    if campaign.canon:
        sections.append(
            "APPROVED CANON:\n" + "\n".join(f"- {fact.text}" for fact in campaign.canon)
        )
    if campaign.memories:
        sections.append(
            "RELEVANT MEMORIES:\n"
            + "\n".join(f"- {fact.text}" for fact in campaign.memories)
        )
    if campaign.characters:
        char_lines: list[str] = []
        for char in campaign.characters:
            line = f"- {char.name}: {char.description}".rstrip()
            if char.goals:
                line += f" | goals: {', '.join(char.goals)}"
            if char.known_facts:
                line += f" | knows: {', '.join(char.known_facts)}"
            char_lines.append(line)
        sections.append("ACTIVE CHARACTER CONTEXT:\n" + "\n".join(char_lines))
    if campaign.unresolved_threads:
        sections.append(
            "UNRESOLVED THREADS:\n" + "\n".join(f"- {item}" for item in campaign.unresolved_threads)
        )
    return "\n\n".join(sections)
