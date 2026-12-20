# Aliquot

A sample chain-of-custody and kit-order middleware API: Flask + Postgres, containerized, with HMAC-verified webhook intake and enforced sample state-machine transitions.

**▶ Try it in your browser:** https://aliquot.onrender.com/docs (no account, no install, demo key pre-filled)

## What it does

Aliquot models the two halves of a typical lab-ops backend:

- **Internal LIMS** — samples move through a defined lifecycle (`REGISTERED → RECEIVED → ACCESSIONED → IN_TESTING → COMPLETE`, with `REJECTED`/`FAILED_QC` branches). Every status change is recorded as an append-only custody event that can never be updated or deleted, enforced at both the ORM level and the Postgres level via a trigger.
- **E-commerce middleware** — a kit-order webhook endpoint (HMAC-signature verified, idempotent on replay) takes an external order payload and creates the customer, order, and sample records that feed into the LIMS side.

## Try it live — no setup required

The API is deployed on Render with Postgres on Neon. It runs on Render's free tier, so **the first request after it's been idle can take up to a minute** while the instance wakes. Requests are fast after that.

### Option 1: In your browser (recommended)

Open **https://aliquot.onrender.com/docs**. It's interactive Swagger UI served by the API itself, with the demo API key already filled in: open an endpoint and click **Execute**.

Each visit generates its own accession id and pre-fills it everywhere, so you can register a sample and walk it through the state machine (pick each step from the **Examples** dropdown, including an illegal skip that returns 409) without colliding with other visitors. The webhook endpoint comes pre-filled with a signed order, so you can watch a replay get ignored, or edit a value and watch the signature check reject it.

### Option 2: Postman

For an automated run with pass/fail checks (17 requests, 34 assertions): in Postman click **Import** → **Link**, paste the URL below, then **Run** the collection. Postman requires an account; the browser option above doesn't.

```
https://raw.githubusercontent.com/Davidc45/aliquot/main/aliquot.postman_collection.json
```

| Folder | What it shows |
|---|---|
| **1 · Quick tour** | Health check, an HMAC-signed webhook replay being ignored (idempotency), paginated list, sample detail |
| **2 · Walk your own sample through the state machine** | Registers a fresh sample with a unique accession id, moves it to `COMPLETE`, and hits two illegal transitions along the way (409s) |
| **3 · Error handling** | 401 (missing key, forged webhook), 422 (field-level validation), 409 (duplicate accession id), 404 |

### Option 3: curl

```bash
BASE=https://aliquot.onrender.com
KEY=4a746bc9f826aec92359318f6641c2aee02e254fcb9d3d477c599e71d91da5bf
ID=TRY-$(date +%s)   # a fresh accession id for your own sample

# Health check (slow on the first call if the instance is asleep)
curl $BASE/health/

# Kit-order webhook replay: this order was already delivered, so the API
# answers "ignored: duplicate delivery" instead of creating duplicates.
# The signature covers the exact body bytes; editing the body returns 401.
curl -X POST $BASE/api/v1/webhooks/kit-orders \
  -H "Content-Type: application/json" \
  -H "X-Signature: 45c4bfda8fb240a642307ccbcf196dfc32ba9d18a19b6b9148d07eb664161f6f" \
  -d '{"external_order_id":"DEMO-ORDER-001","ordered_at":"2026-09-14T12:00:00","customer":{"name":"Demo Customer","email":"demo@example.com","external_ref":"shopify-demo-1"},"samples":[{"accession_id":"DEMO-ACC-001","sample_type":"saliva"},{"accession_id":"DEMO-ACC-002","sample_type":"blood"}]}'

# List samples
curl -H "X-API-Key: $KEY" $BASE/api/v1/samples

# Register your own sample (attached to the demo kit order)
curl -X POST $BASE/api/v1/samples \
  -H "Content-Type: application/json" -H "X-API-Key: $KEY" \
  -d "{\"accession_id\": \"$ID\", \"kit_order_id\": 1, \"sample_type\": \"saliva\"}"

# Legal transition: REGISTERED -> RECEIVED
curl -X POST $BASE/api/v1/samples/$ID/transitions \
  -H "Content-Type: application/json" -H "X-API-Key: $KEY" \
  -d '{"to_status": "RECEIVED", "actor": "demo-reviewer"}'

# Illegal transition: RECEIVED -> COMPLETE is rejected with a 409 and the error envelope
curl -X POST $BASE/api/v1/samples/$ID/transitions \
  -H "Content-Type: application/json" -H "X-API-Key: $KEY" \
  -d '{"to_status": "COMPLETE", "actor": "demo-reviewer"}'
```

The demo database is shared, so the list results will include samples other visitors created.

## Architecture

```
Shopify/3rd-party  --(HMAC-signed webhook)-->  POST /api/v1/webhooks/kit-orders
API client         --(X-API-Key header)---->   /api/v1/samples/*
                                                       |
                                                       v
                                                routes (thin)
                                                       |
                                                       v
                                                service layer
                                          (business rules, state-machine
                                                  enforcement)
                                                       |
                                                       v
                                                SQLAlchemy models
                                                       |
                                                       v
                                                    Postgres
                                    customers, kit_orders, samples,
                                    storage_locations, custody_events
                                  (append-only -- ORM + trigger enforced)
```

Routes stay thin; business rules (including illegal-transition rejection) live in the service layer; models hold persistence only.

### Key data model constraints

- `Customer.email` — required, unique (dedup key, also used for notifications)
- `Customer.external_ref` — optional, unique when present (not every customer originates from a Shopify order)
- `KitOrder.external_order_id` — required, unique; this is the dedupe key that makes webhook replay protection work
- `KitOrder.status` — a plain string, deliberately not an enum. Order-fulfillment status is a shallower lifecycle than a sample's; the full enum + transition-validation treatment is reserved for `Sample.status`, where correctness matters most for this project's purpose
- `KitOrder.raw_payload` — Postgres `JSONB` (not the generic `db.JSON`), so the stored payload is indexable and queryable, not just re-parsed text on every read
- `KitOrder.ordered_at` — no default; always explicit from the inbound payload. This timestamp is a fact about an external event (when the order was placed on Shopify's side), not about this system's own processing, so silently defaulting it would quietly record the wrong time under any latency

Migrations apply in dependency order: `customers → storage_locations → kit_orders → samples → custody_events`, plus a separate migration adding the append-only trigger.

## Stack decisions

| Decision | Rationale |
|---|---|
| Flask over Django | Right fit for an API + middleware layer, not a CMS with an admin: assemble only what's needed. |
| Postgres over SQLite, even in dev | Real `ENUM` and `JSONB` support, matching the actual deploy target. SQLite would mask bugs that only surface against real Postgres constraints. |
| SQLAlchemy ORM for CRUD | Removes boilerplate and protects against injection on the standard path. |
| Marshmallow for request validation | Keeps parsing/validation out of view functions; produces field-level error details a frontend can render. |
| API key auth, not JWT | Server-to-server middleware doesn't need user sessions, so the simpler mechanism is the correct one. |
| Append-only enforced at 3 layers | (1) An ORM `before_update`/`before_delete` listener: fast, in-process, fails immediately for anything going through the app. (2) A Postgres trigger, shipped as raw SQL in its own migration: the real guarantee, since it holds regardless of what's connecting, not just what goes through the ORM. (3) Service-layer convention: no update/delete function for `CustodyEvent` is ever written; the service layer only inserts new rows, documenting the intent even though it isn't independently enforced. |
| gunicorn, not `app.run()` | The Flask dev server is single-process and explicitly not for production use. |
| Render + Neon | The web service runs as a Docker container on Render; Postgres is hosted separately on Neon, so the database isn't tied to the compute provider's free-tier limits. |

## API surface

The full contract (request/response schemas, examples, error codes) is in [`app/docs/openapi.json`](app/docs/openapi.json) and rendered at [`/docs`](https://aliquot.onrender.com/docs).

```
GET    /docs                                       interactive API docs (/ redirects here)
GET    /health/

GET    /api/v1/samples                             list + filter (?status=) + paginate (?page=, ?per_page=)
POST   /api/v1/samples                             register a sample
GET    /api/v1/samples/<accession_id>              detail
PATCH  /api/v1/samples/<accession_id>              partial update (sample_type, storage_location_id)
POST   /api/v1/samples/<accession_id>/transitions  move status (state-machine validated)

POST   /api/v1/webhooks/kit-orders                 HMAC verified, idempotent on replay
```

All `/api/v1/samples/*` routes require an `X-API-Key` header. The webhook endpoint is authenticated separately via an HMAC-SHA256 signature over the raw request body (`X-Signature` header) rather than an API key, since it verifies the sender rather than a caller identity.

### Legal transitions

| From | To |
|---|---|
| `REGISTERED` | `RECEIVED`, `REJECTED` |
| `RECEIVED` | `ACCESSIONED`, `REJECTED` |
| `ACCESSIONED` | `IN_TESTING`, `FAILED_QC` |
| `IN_TESTING` | `COMPLETE`, `FAILED_QC` |
| `COMPLETE`, `REJECTED`, `FAILED_QC` | — (terminal) |

Anything else returns `409 ILLEGAL_TRANSITION`, and no custody event is written.

### Error envelope

Every error the API raises uses a consistent envelope. `details` is always present as a key: `null` when unused, an array of `{field, issue}` objects when a request fails field-level validation:

```json
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "Invalid sample data.",
    "details": [
      { "field": "accession_id", "issue": "Missing data for required field." }
    ]
  }
}
```
```json
{
  "error": {
    "code": "ILLEGAL_TRANSITION",
    "message": "Cannot transition sample from RECEIVED to COMPLETE.",
    "details": null
  }
}
```

`code` is a small fixed set, not an ad-hoc string per exception:

| Code | Status |
|---|---|
| `BAD_REQUEST` | 400 |
| `AUTH_REQUIRED` | 401 |
| `NOT_FOUND` | 404 |
| `CONFLICT` | 409 |
| `ILLEGAL_TRANSITION` | 409 |
| `VALIDATION_ERROR` | 422 |

## Running it locally

### With Docker (recommended — no manual setup steps)

```bash
git clone https://github.com/Davidc45/aliquot.git
cd aliquot
cp .env.example .env   # fill in SECRET_KEY, WEBHOOK_SECRET, API_KEY (see below)
docker compose up --build
```

Compose starts Postgres 16 alongside the app and wires up `DATABASE_URL` for you. Migrations run automatically on container start, and the API is then live at `http://localhost:5000`, with docs at `http://localhost:5000/docs` (click **Authorize** to enter your own `API_KEY`). The demo key and webhook signature only match the live deployment's secrets, so sign your own payloads locally:

```bash
python -c "import hmac,hashlib,sys; print(hmac.new(b'YOUR_WEBHOOK_SECRET', open(sys.argv[1],'rb').read(), hashlib.sha256).hexdigest())" payload.json
```

### Without Docker

Requires Python 3.13 and a local Postgres instance.

```bash
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # fill in real values, including DATABASE_URL
flask db upgrade
python wsgi.py
```

### Environment variables

| Variable | Purpose |
|---|---|
| `SECRET_KEY` | Flask session/CSRF signing key |
| `DATABASE_URL` | Postgres connection string |
| `WEBHOOK_SECRET` | Shared secret used to verify inbound webhook HMAC signatures |
| `API_KEY` | Shared key required on all `/api/v1/samples/*` requests |

Generate secure values with:
```bash
python -c "import secrets; print(secrets.token_hex(32))"
```

In development, `SECRET_KEY` and `DATABASE_URL` fall back to local defaults if unset. When `FLASK_ENV=production`, `ProductionConfig.init_app()` checks `SECRET_KEY`, `DATABASE_URL`, `WEBHOOK_SECRET`, and `API_KEY` at the moment that config is applied to the app (not merely on import) and raises immediately if any are missing, rather than starting up in a partially configured state.

## Project structure

```
app/
├── __init__.py          create_app factory
├── config.py            environment-based config (dev/testing/production)
├── extensions.py        db, migrate — instantiated bare
├── errors.py            exception hierarchy + consistent JSON error envelope
├── auth/decorators.py   @require_api_key
├── docs/                OpenAPI spec + Swagger UI page served at /docs
├── health/              health check route
├── orders/              Customer, KitOrder models
├── storage/             StorageLocation model
├── samples/             Sample, CustodyEvent models, service layer, routes, schemas
└── integrations/        webhook receiver (HMAC verification, idempotent intake)
migrations/              Alembic migrations, including the raw-SQL append-only trigger
aliquot.postman_collection.json   live-demo collection with pass/fail checks
```
