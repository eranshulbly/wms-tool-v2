# WMS v2 — Backend

FastAPI + PostgreSQL backend for the Warehouse Management System (v2). The
frontend (web + Android) is a separate project and consumes this API.

> 📄 **[AI_CONTEXT.md](AI_CONTEXT.md)** is the single, always-current map of the
> whole codebase (stack, architecture, every file, conventions, status) — paste
> it into an AI model for full context. Keep it updated as the project changes.

## Stack

- **Python 3.12** / **FastAPI**
- **PostgreSQL 16** (Amazon RDS in production)
- **SQLAlchemy 2.0** ORM + **Alembic** migrations
- **Pydantic v2** for settings & schemas
- **Docker** / Docker Compose for local dev
- Target deploy: **AWS ECS Fargate** behind an ALB, RDS PostgreSQL

## Project layout

```
app/
  main.py            # FastAPI app entrypoint
  core/
    config.py        # Settings (env-driven)
    database.py      # Engine, session, Base, get_db dependency
  api/routes/        # API routers (start here for new endpoints)
    health.py
  models/            # SQLAlchemy ORM models (register in models/__init__.py)
  schemas/           # Pydantic request/response models
alembic/             # Database migrations
tests/               # Pytest tests
```

## Run locally (Docker)

```bash
docker compose up --build
```

API: http://localhost:8000  ·  Interactive docs: http://localhost:8000/docs

## Run locally (without Docker)

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env          # then start a local Postgres and adjust DATABASE_URL
uvicorn app.main:app --reload
```

## Database migrations (Alembic)

```bash
# After adding/changing a model (and importing it in app/models/__init__.py):
alembic revision --autogenerate -m "describe change"
alembic upgrade head
```

## Tests

```bash
pytest
```

## Inventory correctness (when building features)

This is an inventory system — favor SQL-level atomicity over read-modify-write
in Python:

- Keep an **append-only ledger** (`inventory_transactions`) as the source of
  truth, with a derived `stock` table for current quantities.
- Use **atomic conditional updates** for stock changes, e.g.
  `UPDATE stock SET qty = qty - :n WHERE ... AND qty >= :n` and check rowcount.
- Use `SELECT ... FOR UPDATE` (and `FOR UPDATE SKIP LOCKED` for task queues)
  inside transactions for multi-row read-modify-write.
- Accept an **idempotency key** on mutating requests so retries don't double-apply.
- Use **optimistic locking** (a `version` column) for concurrent edits.
