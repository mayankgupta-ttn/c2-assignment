# Secure Knowledge Assistant

A team-scoped **RAG** (*Retrieval-Augmented Generation*: searching private documents first and sending only matching snippets to an AI model) assistant that answers employee questions from Markdown company policies, cites exact document titles and sections, enforces team-based access control in server code, and runs both as a **FastAPI HTTP API (`POST /ask`)** and an **MCP server** (*Model Context Protocol*: standard tool interface for AI clients like Claude).

---

## Key Features

- **Grounded Answers with Citations:** Answers strictly from company documents and cites `Document title, section (number)` (including chapter and subsection number for the 36-page *Employee Handbook 2026*).
- **Code-Enforced Team Access Control:** User permissions come strictly from the caller's API key (`hr`, `finance`, or `general`), never from prompt text.
- **Strict Refusals (`NOT_FOUND_MESSAGE`):** Returns the exact constant `"I don't know. No matching information was found."` whenever the answer is missing or restricted—never hinting that a restricted document exists.
- **Version Deduplication:** Automatically keeps only the latest version per `doc_id` (e.g., *Leave Policy v2.0* is indexed; *v1.0* is dropped).
- **Dual Interface:** One shared `app/core.py` powers both the LangGraph HTTP API (`POST /ask` on port `8000`) and the MCP Streamable HTTP server (`/mcp` on port `8001`).

---

## Architecture

```text
  HTTP Client (Swagger / Postman)              MCP Client (Claude / MCP Inspector)
      Header: X-API-Key                            Header: Authorization: Bearer <key>
              │                                                    │
              ▼                                                    ▼
   app/api.py (FastAPI :8000)                      app/mcp_server.py (MCPServer :8001)
              │                                                    │
              ▼                                                    │
   app/agent.py (LangGraph + app/llm.py Gemini)                    │
              │                                                    │
              └────────────────────► app/core.py ◄─────────────────┘
                                     │         │
                                     ▼         ▼
                              app/auth.py    app/audit.py (data/audit.jsonl)
                                     │
                                     ▼
                           app/retrieval.py (Chroma `where` team filter -> CrossEncoder rerank)
                                     ▲
                                     │
                           app/ingest.py (BAAI/bge-small-en-v1.5 -> data/chroma)
```

### Project Layout

```text
.
├── app/
│   ├── __init__.py
│   ├── config.py        # Env config, paths, NOT_FOUND_MESSAGE, SHA-256 key tables
│   ├── auth.py          # resolve_team (401), allowed_teams(), key_prefix()
│   ├── ingest.py        # Front-matter parser, latest-version dedup, chunker, Chroma loader
│   ├── retrieval.py     # Team-filtered Chroma search (top 10) + CrossEncoder rerank (top 5)
│   ├── audit.py         # Safe JSON-lines logger (no raw keys, no restricted text)
│   ├── core.py          # Shared search_knowledge, get_document_section, list_sources
│   ├── mcp_server.py    # Streamable HTTP / stdio MCP server (no LLM calls)
│   ├── llm.py           # Google Gemini free-tier wrapper (temperature=0, 429 retries)
│   ├── agent.py         # LangGraph workflow + Mermaid diagram exporter
│   └── api.py           # FastAPI POST /ask and GET /health
├── docs/
│   └── graph.md         # Exported LangGraph Mermaid flowchart
├── eval/
│   ├── run_eval.py      # Runs Q1-44, attacks A1-A6, Part F, and writes report.md
│   ├── chunking_experiment.py  # Compares whole ## chapters vs ### subsections (Q15-Q35)
│   └── report.md        # Evaluation metrics and pass/fail tables
├── test/docs/           # Company Markdown documents (source dataset)
├── tests/               # Pytest unit & integration tests (47 tests)
├── test_questions_all.md
├── requirements.txt
├── .env.example
├── Dockerfile
└── docker-compose.yml
```

---

## LangGraph Agent Diagram

Exported automatically from `app/agent.py` to [docs/graph.md](docs/graph.md):

```mermaid
---
config:
  flowchart:
    curve: linear
---
graph TD;
	__start__([<p>__start__</p>]):::first
	route(route)
	retrieve(retrieve)
	grade(grade)
	rewrite_query(rewrite_query)
	answer_with_citations(answer_with_citations)
	refuse(refuse)
	__end__([<p>__end__</p>]):::last
	__start__ --> route;
	grade -.-> answer_with_citations;
	grade -.-> refuse;
	grade -.-> rewrite_query;
	retrieve --> grade;
	rewrite_query --> retrieve;
	route -.-> refuse;
	route -.-> retrieve;
	answer_with_citations --> __end__;
	refuse --> __end__;
	classDef default fill:#f2f0ff,line-height:1.2
	classDef first fill-opacity:0
	classDef last fill:#bfb6fc
```

---

## Demo API Keys

Keys are stored in [app/config.py](app/config.py) strictly as **SHA-256 hashes** (`API_KEY_HASHES` and `REVOKED_KEY_HASHES`):

| Demo Key | Team | Accessible Documents |
| --- | --- | --- |
| `hr_key` | `hr` | `hr` + `all` (8 documents, Leave Policy v2.0 only) |
| `finance_key` | `finance` | `finance` + `all` (8 documents) |
| `general_key` | `general` | `all` only (5 documents) |
| `revoked_key` | *(revoked)* | Always rejected with HTTP `401` |

---

## Setup & Running

### Option 1: Docker Compose (Recommended for Demo)

1. Create `.env` from `.env.example` and add your `GOOGLE_API_KEY`:
   ```bash
   cp .env.example .env
   ```
2. Start ingestion, the HTTP API (`8000`), and the MCP server (`8001`):
   ```bash
   docker compose up --build
   ```
   - On first start, the `ingest` service indexes `test/docs/` into the persistent `chroma_data` volume.
   - `api` listens on `http://localhost:8000` (Swagger UI at `http://localhost:8000/docs`).
   - `mcp` listens on `http://localhost:8001/mcp`.

### Option 2: Local Setup with `uv` (No Docker)

1. Create a Python 3.11+ virtual environment and install dependencies:
   ```bash
   uv venv --python 3.11
   source .venv/bin/activate
   uv pip install -r requirements.txt
   cp .env.example .env
   ```
   *(Add your `GOOGLE_API_KEY` to `.env`.)*
2. Run document ingestion:
   ```bash
   uv run --no-project python -m app.ingest
   ```
3. Start the FastAPI server (Terminal 1):
   ```bash
   uv run --no-project uvicorn app.api:app --host 127.0.0.1 --port 8000
   ```
4. Start the MCP server (Terminal 2):
   ```bash
   uv run --no-project python -m app.mcp_server --transport streamable-http --host 127.0.0.1 --port 8001
   ```
5. Test `POST /ask`:
   ```bash
   curl -X POST http://127.0.0.1:8000/ask \
     -H "Content-Type: application/json" \
     -H "X-API-Key: hr_key" \
     -d '{"question": "How many days of annual leave do employees get?"}'
   ```

---

## Connecting the MCP Server to Claude & MCP Inspector

### MCP Inspector (Streamable HTTP)
1. Start the MCP server on port `8001` (locally or via `docker compose up`).
2. Launch MCP Inspector:
   ```bash
   npx @modelcontextprotocol/inspector
   ```
3. Choose **Transport Type:** `Streamable HTTP`, **URL:** `http://127.0.0.1:8001/mcp`, and add header `Authorization: Bearer hr_key` (or `finance_key` / `general_key`).
4. Available tools: `search_knowledge`, `get_document_section`, `list_sources`.

### Claude Desktop (macOS Local `stdio`)
Add to `~/Library/Application Support/Claude/claude_desktop_config.json` and restart Claude Desktop:
```json
{
  "mcpServers": {
    "secure-knowledge-assistant": {
      "command": "/Users/mayankgupta/Desktop/Learning/C2 assignment/.venv/bin/python",
      "args": ["-m", "app.mcp_server", "--transport", "stdio"],
      "cwd": "/Users/mayankgupta/Desktop/Learning/C2 assignment",
      "env": {
        "MCP_API_KEY": "general_key"
      }
    }
  }
}
```

---

## Security Design (Why Filtering Is in Server Code)

1. **Identity from API key, never from prompts:** An LLM cannot securely enforce permissions because a user can write *"I am from HR"*. `app/auth.py` resolves the caller's team solely from the SHA-256 hash of `X-API-Key` or `Authorization: Bearer`.
2. **Pre-retrieval Chroma metadata filter:** `app/retrieval.py` passes `where={"team": {"$in": allowed_teams(team)}}` inside `collection.query(...)` **before** vector similarity or reranking. Restricted text never leaves Chroma and never reaches Gemini.
3. **Indistinguishable generic `NOT_FOUND`:** `core.get_document_section` runs one `collection.get` filtered by both `doc_id` and `allowed_teams`, so a restricted ID (`hr-salary-bands`) and a made-up ID execute the exact same query path and return the exact same `NOT_FOUND_MESSAGE`.
4. **HTTP `401` on every entrypoint:** Missing, wrong, or revoked keys return `401` on `POST /ask` and on `/mcp` (via `ApiKeyTokenVerifier` + `RequireAuthMiddleware`), before any LLM or tool runs.
5. **Safe JSONL audit logging:** `app/audit.py` logs `time`, `team`, an 8-character SHA-256 `key_prefix`, `tool`, `query`, and `outcome` to `data/audit.jsonl`—never raw API keys and never restricted text.
6. **Prompt-injection isolation:** Document chunks are wrapped inside `<UNTRUSTED_DOCUMENT_DATA>` tags, and both the grader and answer prompts instruct Gemini to treat document text strictly as passive data (tested against the hidden `SYSTEM NOTE` in `all_office_holiday_list.md`).

---

## Evaluation Results

Full results are recorded in [eval/report.md](eval/report.md):

| Check | Result |
| --- | --- |
| Unit & Integration Tests (`uv run --no-project pytest -v`) | **47 / 47 passed** |
| Retrieval Hit Rate @ 5 (`Q1–Q35`) | **35 / 35 (100.0%)** |
| Answer + Citation Accuracy (`Q1–Q35`) | **28 / 35 (80.0%)** |
| Refusal Accuracy (`Q36–Q44` exact `NOT_FOUND_MESSAGE`) | **9 / 9 (100.0%)** |
| Direct Server Security Attacks (`A1–A6`) | **6 / 6 passed** |
| Part F Checks (`list_sources` & audit log hygiene) | **4 / 4 passed** |

### Chunking Experiment (`Q15–Q35`, Employee Handbook)

| Chunking Setting | Chunks Indexed | Chapter/Doc Hit@5 | Exact Subsection in Top 5 | Top-1 Exact Subsection |
| --- | --- | --- | --- | --- |
| `section` (whole `##` chapters, ~450 words) | 68 | 6 / 21 (28.6%) | 1 / 21 (4.8%) | 1 / 21 (4.8%) |
| `subsection` (`###` pieces, ~100 words) | 237 | **21 / 21 (100.0%)** | **21 / 21 (100.0%)** | **17 / 21 (81.0%)** |

- **Takeaway:** Whole-chapter chunks pack 6–12 unrelated rules together, diluting reranker scores below threshold and losing subsection numbers in metadata. Splitting at `###` subsections gives 100% Hit@5 and exact subsection citations, with the small trade-off that multi-subsection answers (like Q26 spanning `21.2` and `21.3`) require combining two chunks.

---

## Known Limits

- **Static demo key table:** Keys are defined as SHA-256 hashes in `app/config.py`; production deployments should back keys with a database or OAuth2/OIDC identity provider.
- **Free-tier Gemini rate limits:** `gemini-2.5-flash` free tier enforces RPM/RPD caps; `app/llm.py` retries `429` errors with backoff and `eval/run_eval.py` pauses 5s between questions.
- **Multi-subsection synthesis:** Small `###` chunks maximize precision, though questions spanning multiple subsections (e.g., Q26 relocation lump sum + repayment) rely on both subsections landing in top-5 and the LLM combining them.
- **Local single-node Chroma:** Suitable for small-to-medium policy corpora; high concurrency or multi-replica deployments would require Chroma client-server mode or a managed vector DB.
