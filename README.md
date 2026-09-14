# Aliquot

A sample chain-of-custody and kit-order middleware API — Flask + Postgres, containerized, with HMAC-verified webhook intake and enforced sample state-machine transitions.

**Disclosure:** this is a self-directed demo project, not affiliated with or built for any specific company.

## What it does

Aliquot models the two halves of a typical lab-ops backend:

- **Internal LIMS** — samples move through a defined lifecycle (`REGISTERED → RECEIVED → ACCESSIONED → IN_TESTING → COMPLETE`, with `REJECTED`/`FAILED_QC` branches). Every status change is recorded as an append-only custody event — never updated or deleted, enforced at both the ORM level and the Postgres level via a trigger.
- **E-commerce middleware** — a kit-order webhook endpoint (HMAC-signature verified, idempotent on replay) takes an external order payload and creates the customer, order, and sample records that feed into the LIMS side.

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
- `KitOrder.external_order_id` — required, unique — this is the dedupe key that makes webhook replay protection work
- `KitOrder.status` — a plain string, deliberately not an enum. Order-fulfillment status is a shallower lifecycle than a sample's; the full enum + transition-validation treatment is reserved for `Sample.status`, where correctness matters most for this project's purpose
- `KitOrder.raw_payload` — Postgres `JSONB` (not the generic `db.JSON`), so the stored payload is indexable and queryable, not just re-parsed text on every read
- `KitOrder.ordered_at` — no default; always explicit from the inbound payload. This timestamp is a fact about an external event (when the order was placed on Shopify's side), not about this system's own processing — silently defaulting it would quietly record the wrong time under any latency

Migrations apply in dependency order: `customers → storage_locations → kit_orders → samples → custody_events`, plus a separate migration adding the append-only trigger.

## Stack decisions

| Decision | Rationale |
|---|---|
| Flask over Django | Right fit for an API + middleware layer, not a CMS with an admin — assemble only what's needed. |
| Postgres over SQLite, even in dev | Real `ENUM` and `JSONB` support, matching the actual deploy target — SQLite would mask bugs that only surface against real Postgres constraints. |
| SQLAlchemy ORM for CRUD | Removes boilerplate and protects against injection on the standard path. |
| Marshmallow for request validation | Keeps parsing/validation out of view functions; produces field-level error details a frontend can render. |
| API key auth, not JWT | Server-to-server middleware doesn't need user sessions — the simpler correct mechanism. |
| Append-only enforced at 3 layers | (1) An ORM `before_update`/`before_delete` listener — fast, in-process, fails immediately for anything going through the app/tests. (2) A Postgres trigger, shipped as raw SQL in its own migration — the real guarantee, since it holds regardless of what's connecting, not just what goes through the ORM. (3) Service-layer convention — no update/delete function for `CustodyEvent` is ever written; the service layer only ever inserts new rows, documenting the intent even though it isn't independently enforced. |
| gunicorn, not `app.run()` | The Flask dev server is single-process and explicitly not for production use. |

## API surface

```
GET    /health/

GET    /api/v1/samples                          list + filter (?status=) + paginate
POST   /api/v1/samples                           register a sample
GET    /api/v1/samples/<accession_id>            detail
PATCH  /api/v1/samples/<accession_id>            partial update
POST   /api/v1/samples/<accession_id>/transitions  move status (state-machine validated)

POST   /api/v1/webhooks/kit-orders               HMAC verified, idempotent on replay
```

All `/api/v1/samples/*` routes require an `X-API-Key` header. The webhook endpoint is authenticated separately via an HMAC signature (`X-Signature` header) rather than an API key, since it verifies the sender rather than a caller identity.

Every error response uses a consistent envelope. `details` is always present as a key — `null` when unused, an array of `{field, issue}` objects when a request fails field-level validation:

```json
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "Invalid sample data.",
    "details": [
      { "field": "email", "issue": "Not a valid email address." }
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

`code` is a small fixed set, not an ad-hoc string per exception: `BAD_REQUEST`, `VALIDATION_ERROR`, `NOT_FOUND`, `AUTH_REQUIRED`, `CONFLICT`, `ILLEGAL_TRANSITION`.

## Try it live — no setup required

Live at **https://aliquot.onrender.com**. These commands are copy-paste ready against the real deployment (note: hosted on Render's free tier, so the first request after idle may take a few seconds to wake up).

```bash
# Health check
curl https://aliquot.onrender.com/health/

# Kit-order webhook intake (HMAC verified, idempotent) — this demo order is
# already seeded in the live DB, so you'll see "ignored: duplicate delivery"
# rather than "created" — that's the idempotency guarantee working as designed,
# not a bug. It also means the samples below already exist to query against.
curl -X POST https://aliquot.onrender.com/api/v1/webhooks/kit-orders \
  -H "Content-Type: application/json" \
  -H "X-Signature: 45c4bfda8fb240a642307ccbcf196dfc32ba9d18a19b6b9148d07eb664161f6f" \
  -d '{"external_order_id":"DEMO-ORDER-001","ordered_at":"2026-09-14T12:00:00","customer":{"name":"Demo Customer","email":"demo@example.com","external_ref":"shopify-demo-1"},"samples":[{"accession_id":"DEMO-ACC-001","sample_type":"saliva"},{"accession_id":"DEMO-ACC-002","sample_type":"blood"}]}'

# List samples (requires API key)
curl -H "X-API-Key: 4a746bc9f826aec92359318f6641c2aee02e254fcb9d3d477c599e71d91da5bf" \
  https://aliquot.onrender.com/api/v1/samples

# Get one sample by accession id
curl -H "X-API-Key: 4a746bc9f826aec92359318f6641c2aee02e254fcb9d3d477c599e71d91da5bf" \
  https://aliquot.onrender.com/api/v1/samples/DEMO-ACC-001

# Move it through the state machine (legal transition)
curl -X POST https://aliquot.onrender.com/api/v1/samples/DEMO-ACC-001/transitions \
  -H "Content-Type: application/json" \
  -H "X-API-Key: 4a746bc9f826aec92359318f6641c2aee02e254fcb9d3d477c599e71d91da5bf" \
  -d '{"to_status": "RECEIVED", "actor": "demo-reviewer"}'

# Attempt an illegal transition (skipping straight to COMPLETE) — demonstrates
# the state machine rejecting an invalid move with a 409 and the error envelope
curl -X POST https://aliquot.onrender.com/api/v1/samples/DEMO-ACC-001/transitions \
  -H "Content-Type: application/json" \
  -H "X-API-Key: 4a746bc9f826aec92359318f6641c2aee02e254fcb9d3d477c599e71d91da5bf" \
  -d '{"to_status": "COMPLETE", "actor": "demo-reviewer"}'
```

This hits a live, shared database — exact responses (especially the transition examples) may vary slightly depending on what earlier visitors have already done to this same demo data. That's expected, not a bug.

## Running it

### With Docker (recommended — no manual setup steps)

```bash
git clone <this-repo>
cd aliquot
cp .env.example .env   # fill in SECRET_KEY, WEBHOOK_SECRET, API_KEY (see below)
docker compose up --build
```

Migrations run automatically on container start. The API is then live at `http://localhost:5000`.

### Locally, without Docker

Requires a local Postgres instance.

```bash
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # fill in real values
flask db upgrade
python wsgi.py
```

### Required environment variables

| Variable | Purpose |
|---|---|
| `SECRET_KEY` | Flask session/CSRF signing key |
| `DATABASE_URL` | Postgres connection string |
| `TEST_DATABASE_URL` | Separate Postgres database for the test suite |
| `WEBHOOK_SECRET` | Shared secret used to verify inbound webhook HMAC signatures |
| `API_KEY` | Shared key required on all `/api/v1/samples/*` requests |

Generate secure values with:
```bash
python -c "import secrets; print(secrets.token_hex(32))"
```

In development, `SECRET_KEY`/`DATABASE_URL` fall back to sane local defaults if unset, and `TEST_DATABASE_URL` is only ever used by the test suite. When `FLASK_ENV=production` is selected, `ProductionConfig.init_app()` checks `SECRET_KEY`, `DATABASE_URL`, `WEBHOOK_SECRET`, and `API_KEY` at the moment that config is actually applied to the app — not merely on import — and raises immediately if any are missing, rather than starting up in a partially-configured state. `TEST_DATABASE_URL` is never required in production.

## Project structure

```
app/
├── __init__.py          create_app factory
├── config.py             environment-based config (dev/testing/production)
├── extensions.py         db, migrate — instantiated bare
├── errors.py              exception hierarchy + consistent JSON error envelope
├── auth/decorators.py     @require_api_key
├── health/                 health check route
├── orders/                  Customer, KitOrder models
├── storage/                  StorageLocation model
├── samples/                   Sample, CustodyEvent models, service layer, routes, schemas
└── integrations/                webhook receiver (HMAC verification, idempotent intake)
migrations/                        Alembic migrations, including the raw-SQL append-only trigger
```
