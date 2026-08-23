# Chronicle Engine

Chronicle Engine is the local-first AI backend for **Chronicle**.

The core rule is simple:

> **Chronicle owns campaign state and canon. Chronicle Engine reasons, retrieves, narrates, validates, and proposes changes.**

The engine is intentionally separate from the Android app so the AI can evolve independently and later serve Android, desktop, or web clients through the same API.

## v0.1 goals

This first milestone establishes the spine of the system:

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

The default provider is `mock`, so v0.1 can be tested before Ollama is installed.

## Local-model provider

When Ollama is installed later, set:

```env
CHRONICLE_PROVIDER=ollama
CHRONICLE_MODEL=<model-name>
```

Chronicle Engine talks to Ollama internally. Chronicle itself only talks to Chronicle Engine.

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
