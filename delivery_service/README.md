# Delivery Service: Run and Usage Guide

This is a standalone FastAPI service for delivering notifications through
Telegram Bot API or WhatsApp Cloud API.

## 1. Install

Run from the repository root:

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r delivery_service/requirements.txt
cp delivery_service/.env.example delivery_service/.env
```

Edit `delivery_service/.env` and provide the credentials for the providers you
will use. Enable the service and the selected channel:

```dotenv
DELIVERY_SERVICE_ENABLED=true
TELEGRAM_ENABLED=true
WHATSAPP_ENABLED=false
```

Keep the `.env` file private.

## 2. Run

```bash
uvicorn app.main:app \
  --app-dir delivery_service \
  --host 127.0.0.1 \
  --port 8001 \
  --reload
```

The API is available at `http://127.0.0.1:8001`.

With Docker:

```bash
docker build -f delivery_service/Dockerfile -t delivery-service .
docker run --env-file delivery_service/.env -p 8001:8000 delivery-service
```

## 3. Check the service

```bash
curl http://127.0.0.1:8001/health
```

Expected response:

```json
{"status":"ok"}
```

## 4. Send a notification

Use `POST /deliver` with a validated request:

```bash
curl -X POST http://127.0.0.1:8001/deliver \
  -H 'Content-Type: application/json' \
  -d '{
    "event_id": "event-1",
    "channel": "telegram",
    "recipient": "123456789",
    "message_type": "text",
    "payload": {"text": "Hello from the delivery service"},
    "idempotency_key": "event-1-telegram",
    "created_at": "2026-08-27T00:00:00Z"
  }'
```

Request fields:

- `event_id` — identifier for the originating event
- `channel` — `telegram` or `whatsapp`
- `recipient` — provider-specific recipient identifier
- `message_type` — `text`, `template`, or `json_document`
- `payload` — provider message data
- `idempotency_key` — unique key used to prevent duplicate sends
- `created_at` — ISO-8601 timestamp

The response status is one of:

- `disabled` — service or selected channel is disabled
- `sent` — provider accepted the message
- `failed` — provider or validation-related delivery failure
- `duplicate` — the idempotency key was already processed

## 5. Run tests

From the repository root:

```bash
pytest delivery_service/tests
```

## 6. Production checklist

- Use HTTPS and restrict access to trusted callers.
- Store provider credentials in a secret manager.
- Configure timeouts and retry limits for your traffic.
- Validate recipient ownership and provider permissions.
- Add authentication and request logging with secrets redacted before exposing
  the service publicly.
