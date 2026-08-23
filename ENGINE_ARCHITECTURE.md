# Chronicle Engine architecture

## Boundary rule

Chronicle is authoritative for persistent campaign state. Chronicle Engine may return narration and structured proposals, but it must never silently redefine approved canon.

## Request path

```text
Chronicle client
    -> Chronicle Engine API
        -> context builder / retrieval
        -> DM planner
        -> model provider
        -> Lorekeeper validation
        -> structured proposal extraction
    <- narration + proposals + validation metadata
```

## Provider boundary

Chronicle Engine owns model-provider integration. The Android app should not need to know whether the underlying model is Ollama, llama.cpp, vLLM, or a remote fallback.

v0.1 ships `mock` and `ollama` providers. More providers can implement the same `ModelProvider` contract.

## Memory boundary

The model is not the database. Long-term campaign knowledge is stored outside model context and retrieved per turn. Every retrieved fact will eventually carry provenance so Review can explain where an AI claim came from.

## Character knowledge boundary

Future character contexts separate global canon from what a character actually knows. Secrets are never automatically copied into another character's prompt context.

## Canon mutation policy

1. Player/Chronicle-approved canon is authoritative.
2. Engine-generated changes become structured proposals.
3. High-confidence trivial state may later support configurable auto-apply rules.
4. Material lore, character, relationship, quest, and timeline changes default to Review.
5. Low-confidence interpretation is surfaced as uncertainty instead of fabricated certainty.

## Import policy

Raw source transcripts are preserved separately from AI interpretations. Extraction and interpretation are distinct stages:

```text
source -> deterministic/raw extraction -> normalized messages -> AI interpretation -> Review -> canon
```

This allows Chronicle to re-run a better importer later without losing the original conversation.
