# AI_CONTEXT — WMS v2 Backend

> **Purpose of this file:** a single, self-contained description of the entire
> backend — stack, architecture, every directory/file, conventions, and status —
> so it can be pasted into an AI model to give full project context in one shot.
>
> **Keep this file up to date.** Whenever structure, modules, conventions, or
> status change, update the relevant section in the same change.
>
> Last structural update: initial scaffold + 5-module skeleton (no business
> logic yet).

---

## 1. What this is

Backend for **WMS v2** (Warehouse Management System), a rebuild of an existing
Flask/MySQL WMS. It is an **inventory system**, so SQL-level transactional
correctness is a first-class concern.

- **Backend only.** The frontend (web + Android) is a separate project that
  consumes this REST API.
- **Scale target:** steady internal use — a few warehouses, < ~200 users.
- **Deploy target:** AWS (ECS Fargate + RDS PostgreSQL).

## 2. Tech stack

| Concern | Choice |
|--------|--------|
| Language | Python 3.12 |
| Web framework | FastAPI |
| DB | PostgreSQL 16 (Amazon RDS in prod) |
| ORM | SQLAlchemy 2.0 |
| Migrations | Alembic |
| Validation / settings | Pydantic v2 / pydantic-settings |
| Driver | psycopg 3 (`postgresql+psycopg://`) |
| Local dev | Docker + Docker Compose (api + postgres) |
| Tests | pytest + httpx (FastAPI TestClient) |
| Lint | ruff (config in `pyproject.toml`) |
| Deploy | AWS ECS Fargate behind ALB; RDS PostgreSQL; S3 (uploads); SQS+worker (future async jobs) |

## 3. Architecture in one paragraph

A **modular monolith**: one deployable FastAPI app, internally split into
independent **modules** with enforced boundaries, so any module can later be
extracted into its own microservice with minimal change. Modules own their
tables, expose a public `service.py` API, never share foreign keys across
boundaries, and react to each other through an in-process **event bus** (later
swappable for AWS SNS/SQS). Full detail in [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## 4. Repository layout (file by file)

```
wms-v2-backend/
├── AI_CONTEXT.md            # THIS FILE — full project context for AI models
├── README.md               # human quickstart (run, migrate, test)
├── docs/
│   └── ARCHITECTURE.md      # modular-monolith design + extraction path
├── pyproject.toml          # pytest + ruff config (pythonpath=".")
├── requirements.txt        # pinned deps (fastapi, sqlalchemy, alembic, psycopg…)
├── Dockerfile              # python:3.12-slim, runs uvicorn app.main:app
├── docker-compose.yml      # api + postgres:16 (local dev)
├── .env.example            # env template (copy to .env)
├── .gitignore
├── alembic.ini             # Alembic config; DB url injected at runtime
├── alembic/
│   ├── env.py              # imports app.models so autogenerate sees all tables
│   ├── script.py.mako      # migration template
│   └── versions/           # migration files (empty so far)
├── tests/
│   └── test_health.py      # sample tests for /health and /
└── app/
    ├── __init__.py
    ├── main.py             # create_app(): mounts routers, registers event handlers
    ├── core/
    │   ├── config.py       # Settings (env-driven): app_name, environment, database_url
    │   └── database.py     # engine, SessionLocal, Base (DeclarativeBase), get_db()
    ├── api/
    │   └── routes/
    │       └── health.py   # /health (liveness), /health/db (readiness)
    ├── models/
    │   └── __init__.py     # aggregates every module's models for Alembic
    ├── schemas/            # (reserved) shared/cross-cutting Pydantic schemas
    ├── shared/
    │   └── events.py       # EventBus + singleton event_bus; Event base class
    └── modules/            # ← the bounded modules (see §5)
        ├── user_auth/
        ├── catalog/
        ├── order/
        ├── inventory/
        └── assignment/
```

### Per-module file shape

Every module under `app/modules/<name>/` uses the same layout:

```
__init__.py    # docstring: responsibility, owned tables, future service boundary
router.py      # APIRouter(prefix=/api/v1/<x>, tags=[...]) — mounted in main.py
service.py     # PUBLIC business logic = this module's API to other modules
models.py      # SQLAlchemy models for tables this module OWNS
schemas.py     # Pydantic request/response models
constants.py   # enums/constants            (only where useful)
events.py      # domain events this module PUBLISHES   (only where useful)
handlers.py    # event subscriptions this module REACTS to (only where useful)
```

## 5. Modules

| Module | Responsibility | API prefix | Owned tables (planned) | Publishes | Subscribes |
|--------|----------------|-----------|------------------------|-----------|------------|
| `user_auth` | Users, dealers, roles, authentication/authorization | `/api/v1/auth` | users, dealers, roles, permissions, user_warehouse_access | — | — |
| `catalog` | SKUs + attributes (name, size, description), images, categories | `/api/v1/catalog` | skus, sku_images, categories | — | — |
| `order` | Order creation, status lifecycle, links to dealer & SKUs | `/api/v1/orders` | orders, order_lines, order_status_history | `OrderCreated`, `OrderStatusChanged` | — |
| `inventory` | Picking, packing, stacking, stock movement, locations, tasks | `/api/v1/inventory` | stock, inventory_transactions (ledger), locations, warehouse_tasks | `TaskCreated`, `TaskCompleted` | — |
| `assignment` | Auto-assign work to free workers based on orders/tasks | `/api/v1/assignment` | assignments, assignment_rules, worker_availability | (future) | `OrderStatusChanged`, `TaskCreated` |

Each module currently exposes a `GET <prefix>` status stub (e.g. `GET /api/v1/orders`
→ `{"module": "order", "status": "ok"}`) to confirm wiring. Real endpoints/models
are added feature by feature.

### Domain enums already defined
- `order/constants.py` → `OrderStatus`: open, picking, packed, dispatched, delivered, cancelled.
- `inventory/constants.py` → `TaskType` (picking/packing/putaway/stacking/stock_move), `TaskStatus`, `MovementType`.

## 6. Cross-module communication

Two mechanisms, both designed to survive a future service split:

1. **Direct call via `service.py`** — for synchronous queries/commands.
   Example: `assignment` asks `user_auth.service` for free workers and
   `inventory.service` to assign a task. Callers import only `service.py`,
   never another module's `models`/`schemas`.

2. **Event bus** (`app/shared/events.py`) — for reactions/decoupling.
   - Publisher: `event_bus.publish(OrderStatusChanged(order_id, old, new))`
   - Subscriber: registered in a module's `handlers.py`, wired at startup by
     `register_handlers()` (called in `app/main.py`).
   - Example flow: `order` status → `picking` ⇒ publishes `OrderStatusChanged`
     ⇒ `assignment.handlers.on_order_status_changed` runs ⇒ assigns a free picker.

When a module is extracted: `service.py` calls become HTTP/RPC; event bus becomes
SNS/SQS. Signatures and event contracts stay the same.

## 7. Boundary rules (non-negotiable, this is what keeps modules splittable)

1. A module **owns its tables**; no other module reads/writes them directly.
2. **No cross-module foreign keys.** Reference other modules' rows by plain ID
   columns (e.g. `order.dealer_id`) and validate via the owner's `service.py`.
3. Cross-module access goes through **`service.py`** only.
4. To *react* to another module, use **events** (publisher must not import the
   subscriber).

## 8. Inventory correctness rules (for when inventory/order features are built)

- Keep `inventory_transactions` **append-only** as the source of truth; derive
  current `stock` from it.
- Mutate stock with **atomic conditional updates**:
  `UPDATE stock SET qty = qty - :n WHERE ... AND qty >= :n` and check rowcount.
- Use `SELECT ... FOR UPDATE` (and `FOR UPDATE SKIP LOCKED` for task queues)
  inside transactions for multi-row read-modify-write.
- Accept an **idempotency key** on mutating requests (mobile retries).
- Use **optimistic locking** (`version` column) for concurrent edits.

## 9. Conventions for adding a feature

1. Pick the owning module. Add the table(s) in its `models.py`.
2. Ensure the module's models are imported in `app/models/__init__.py`
   (already wired per module — add the model class import inside the module).
3. `alembic revision --autogenerate -m "..."` then `alembic upgrade head`.
4. Add Pydantic models in the module's `schemas.py`.
5. Put business logic in `service.py` (this is the module's public API).
6. Expose HTTP endpoints in `router.py`.
7. If other modules must react, publish a domain event from `service.py` and
   subscribe in the consumer's `handlers.py`.
8. Add tests under `tests/`.
9. **Update this file (AI_CONTEXT.md) and docs/ARCHITECTURE.md if structure changed.**

## 10. Run / migrate / test

```bash
# Local (Docker): API + Postgres
docker compose up --build           # http://localhost:8000 , docs at /docs

# Local (no Docker)
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env                 # start a Postgres, set DATABASE_URL
uvicorn app.main:app --reload

# Migrations
alembic revision --autogenerate -m "describe change"
alembic upgrade head

# Tests
pytest
```

Config is env-driven (`app/core/config.py`): `APP_NAME`, `ENVIRONMENT`, `DEBUG`,
`DATABASE_URL` (default `postgresql+psycopg://wms:wms@localhost:5432/wms_v2`).

## 11. Current status

- ✅ Scaffold: FastAPI app, config, DB session, Alembic, Docker, health checks, tests.
- ✅ 5 module skeletons with routers, service/models/schemas stubs, enums, events.
- ✅ Event bus + assignment event subscriptions wired at startup.
- ⬜ No business models/endpoints yet (no migrations applied).
- ⬜ No auth implementation yet.
- ⬜ No AWS IaC (Terraform/CDK) yet.
- ⬜ No async worker (SQS) yet.

### Suggested next steps
1. First real model + migration to validate the DB/Alembic loop (e.g. `user_auth` users).
2. `user_auth`: users + roles + login (JWT).
3. `inventory`: `stock` + append-only `inventory_transactions` ledger.
4. `catalog`: SKUs. 5. `order`: orders + status. 6. `assignment`: rules engine.
