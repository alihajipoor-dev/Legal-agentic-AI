# Core Application: Run and Usage Guide

The core application is a Persian legal RAG service. It uses FastAPI for HTTP,
Inngest for durable workflows, Qdrant for vector storage, and an
OpenAI-compatible service for embeddings and answer generation.

## 1. Install

Requirements:

- Python version specified by `.python-version` and `pyproject.toml`
- Docker and Docker Compose
- Node.js and `npx` for the Inngest development CLI
- An OpenAI-compatible API key

From the repository root:

```bash
uv sync
cp .env.example .env
```

Set the real key in `.env`:

```dotenv
OPENAI_API_KEY=your-provider-key
```

Do not commit `.env` or private documents.

## 2. Start dependencies

Start the local Qdrant instance:

```bash
docker compose -f qdrant_storage/docker-compose.yml up -d
curl http://127.0.0.1:6333/collections
```

The application creates and uses the `docs` collection. The local vector data
is disposable and is excluded from Git.

## 3. Run the core API

From the repository root:

```bash
uv run uvicorn app.api.inngest_app:app \
  --host 127.0.0.1 \
  --port 8000 \
  --reload
```

Open `http://127.0.0.1:8000` for the static frontend. The direct query API is
available at `POST /api/query`.

For Inngest workflows, start the development CLI in another terminal:

```bash
npx inngest-cli@latest dev -u http://127.0.0.1:8000/api/inngest
```

## 4. Ingest a PDF

Send an Inngest event named `rag/inngest_pdf` with:

```json
{
  "pdf_path": "/absolute/path/to/document.pdf",
  "source_id": "document-1"
}
```

`source_id` is optional; when omitted, the PDF path is used. The ingestion
workflow extracts pages, normalizes text, creates chunks and embeddings, and
stores the vectors and metadata in Qdrant.

## 5. Ask a question

### Direct HTTP query

```bash
curl -X POST http://127.0.0.1:8000/api/query \
  -H 'Content-Type: application/json' \
  -d '{
    "question": "سؤال خود را درباره سند وارد کنید",
    "top_k": 5
  }'
```

`top_k` must be between 1 and 10 and defaults to 5.

### Inngest query

Send the event `rag/query_pdf_ai`:

```json
{
  "question": "سؤال خود را درباره سند وارد کنید",
  "top_k": 5
}
```

## 6. Understand the response

Successful responses have this shape:

```json
{
  "status": "answered",
  "language": "fa",
  "answer": [
    {
      "text": "پاسخ مبتنی بر شواهد",
      "sources": ["document-1"]
    }
  ],
  "sources": ["document-1"],
  "num_contexts": 3
}
```

Possible statuses:

- `answered` — retrieved evidence supports a validated Persian answer
- `insufficient_evidence` — no retrieved evidence supports an answer
- `retrieval_failed` — embedding or Qdrant retrieval failed

The answer validator rejects unsupported source IDs, unsupported article
numbers, non-Persian claim text, malformed JSON, and incorrect context counts.

## 7. Run tests

```bash
uv run pytest
```

For troubleshooting, service checks, and failure scenarios, see
[RUNNING_INSTRUCTIONS.txt](../RUNNING_INSTRUCTIONS.txt).
