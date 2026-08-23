# Chronicle Engine

Chronicle Engine is the local-first AI backend for **Chronicle**.

The core rule is simple:

> **Chronicle owns campaign state and canon. Chronicle Engine reasons, retrieves, narrates, validates, and proposes changes.**

The engine is intentionally separate from the Android app so the AI can evolve independently and later serve Android, desktop, or web clients through the same API.

## v0.3 Director's Voice

v0.3 adds the campaign personality layer:

- cinematic narration that interprets player intent without stealing player agency
- distinct group and character reactions
- optional, warm fourth-wall DM commentary
- configurable narrative, commentary, and adult-romance preferences
- physically separate `narrative` and non-canonical `dm_commentary` channels
- evidence-gated proposals that must quote the narrative channel exactly
- a deterministic firewall that prevents commentary-only inventions entering lore
- backward-compatible combined display text for the existing Android client

The native response exposes `narrative` and `dm_commentary` separately. Older OpenAI-compatible
clients receive both in one message, separated by a rule and a `🎲 DM —` label.

## v0.2 first brain

v0.2 keeps the v0.1 API and adds:

- persistent `.env` configuration for Ollama/Qwen
- Unicode-normalized, UTF-8-safe message handling
- stronger DM agency and character-knowledge rules
- structured narrative and review-only state/canon proposals
- deterministic Lorekeeper checks with one configurable repair pass
- Ollama keep-alive, context-window, preload, and unload controls
- expanded unit and API tests

The original spine remains:

- FastAPI HTTP server
- OpenAI-compatible `/v1/chat/completions` endpoint for the existing Chronicle Android provider
- Native `/api/v1/generate` endpoint for richer future integration
- swappable model-provider interface
- deterministic mock provider for development/tests
- Ollama provider for local models
- campaign-context schema
- structured canon proposal schema
- memory retrieval interface
- Lorekeeper continuity-check interface
- DM pipeline orchestration
- health/config endpoints
- tests and CI

No campaign data, transcripts, model weights, tokens, or `.env` secrets belong in this repository.

## Why OpenAI compatibility matters

Chronicle v0.10.1.4 already has an `OpenAiCompatibleProvider` that calls:

`POST {baseUrl}/chat/completions`

Chronicle Engine therefore exposes `POST /v1/chat/completions`. Once the server is running, the current Android app can eventually point at:

- Base URL: `http://<PC-IP>:8765/v1`
- Model: whatever Chronicle Engine is configured to use
- API key: blank for local-only development

The richer native endpoint will be used later when Chronicle is updated to send structured campaign context instead of flattening everything into one prompt.

## Run locally

Python 3.11+ is recommended.

```bash
python -m venv .venv
```

Windows PowerShell:

```powershell
.\.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
copy .env.example .env
chronicle-engine
```

macOS/Linux:

```bash
source .venv/bin/activate
pip install -e ".[dev]"
cp .env.example .env
chronicle-engine
```

Then open:

- API: `http://127.0.0.1:8765`
- Swagger docs: `http://127.0.0.1:8765/docs`
- Health: `http://127.0.0.1:8765/health`

The code default remains `mock`, so tests and a first launch work before Ollama is installed.
Copying `.env.example` opts a machine into the persistent Ollama/Qwen configuration.

## Local-model provider

When Ollama is installed later, set:

```env
CHRONICLE_PROVIDER=ollama
CHRONICLE_MODEL=qwen2.5:14b
CHRONICLE_OLLAMA_KEEP_ALIVE=10m
CHRONICLE_OLLAMA_CONTEXT_WINDOW=32768
CHRONICLE_OLLAMA_THINK=false
CHRONICLE_OLLAMA_MAX_OUTPUT_TOKENS=768
```

Thinking is disabled by default for responsive Qwen3 storytelling. It can be enabled for
offline or quality-first tasks. The output-token cap prevents an unexpectedly long model
generation from blocking an interactive turn.

Chronicle Engine talks to Ollama internally. Chronicle itself only talks to Chronicle Engine.

The model can also be managed explicitly with `POST /api/v1/models/load` and
`POST /api/v1/models/unload`. Set `CHRONICLE_OLLAMA_PRELOAD_MODEL=true` to warm it at
startup, or `CHRONICLE_OLLAMA_UNLOAD_ON_SHUTDOWN=false` to leave it resident.

That separation lets us benchmark and replace the underlying model without changing the app.

## Roadmap

### v0.2 — Retrieval and persistent memory
- campaign document ingestion
- embeddings/vector search
- layered memories
- source provenance
- relevance + recency ranking

### v0.3 — Character minds and relationships
- per-character knowledge boundaries
- beliefs/secrets/goals
- relationship state and event history

### v0.4 — Lorekeeper
- contradiction checks against approved canon
- uncertainty scoring
- repair/regeneration loop
- proposal confidence

### v0.5 — Intelligent imports
- structured transcript parser
- resumable extraction jobs
- ChatGPT shared-link browser extractor
- import review payloads compatible with Chronicle

### v0.6+ — Full DM engine
- scene planner
- rules/combat tools
- pacing and unresolved-thread retrieval
- world-state simulation
