# Legal RAG and Notification Platform

This repository contains two separate applications:

1. The **core application**, which ingests legal PDFs, indexes their content in
   Qdrant, retrieves relevant evidence, and returns validated Persian answers.
2. The **delivery application**, which sends approved notification payloads to
   Telegram or WhatsApp.

The delivery application is deliberately independent. It does not import or
call the core application's AI, Inngest, Qdrant, LlamaIndex, or OpenAI code.

## Core application logic

The core application follows a retrieval-augmented generation (RAG) pipeline:

```text
PDF
  -> PDF extraction
  -> Unicode/text normalization
  -> sentence-aware chunks
  -> metadata classification
  -> embeddings
  -> Qdrant collection: docs

Question
  -> question embedding
  -> Qdrant similarity search
  -> current and historical context separation
  -> answer generation
  -> strict schema and evidence validation
  -> Persian JSON response
```

Each chunk keeps its source file, page, position, section type, article number,
legal status, OCR warnings, and source identifier. The answer generator can use
only retrieved context. It must return Persian human-readable claims and source
IDs that exist in that context.

The core app exposes the same capabilities in two ways:

- A direct HTTP endpoint at `POST /api/query`.
- Inngest functions for PDF ingestion (`rag/inngest_pdf`) and asynchronous
  querying (`rag/query_pdf_ai`).

When there is no supporting context, the result is
`status: "insufficient_evidence"`. If embedding or Qdrant retrieval fails, the
result is `status: "retrieval_failed"`. The application does not fall back to
an answer from model memory.

## Delivery application logic

The delivery application receives a validated delivery request, selects the
requested provider, and returns a normalized result:

```text
JSON request
  -> Pydantic validation
  -> feature and channel checks
  -> idempotency check
  -> Telegram or WhatsApp provider
  -> retry/timeout handling
  -> normalized delivery response
```

Supported channels are Telegram and WhatsApp. Supported message types are
`text`, `template`, and `json_document` (provider support varies by type).
Delivery flags are disabled by default. A disabled channel returns `disabled`
without making an external request. Reusing an idempotency key returns
`duplicate` instead of sending the same notification again.

## Repository boundaries

- `app/` — core application source code
- `app/README.md` — core application run and usage guide
- `delivery_service/` — standalone delivery application
- `delivery_service/README.md` — delivery application run and usage guide
- `qdrant_storage/` — local Qdrant Compose definition; database contents are
  intentionally ignored by Git
- `.env.example` files — configuration templates without real credentials

For setup and operation, use the README inside the application you want to
run.
