# AI_CONTEXT — WMS v2 Backend

> **Purpose of this file:** a single, self-contained description of the entire
> backend — stack, architecture, every directory/file, conventions, and status —
> so it can be pasted into an AI model to give full project context in one shot.
>
> **Keep this file up to date.** Whenever structure, modules, conventions, or
> status change, update the relevant section in the same change.
>
> Last structural update: user_auth, order, assignment, and catalog schemas
> implemented (migrations 0001–0005); inventory has a minimal `warehouses`
> table (migration 0006). user_auth auth flow (login/JWT/RBAC enforcement),
> inventory warehouse CRUD-light, and the full order lifecycle (create/
> approve/reject/cancel/list/get) are now implemented end-to-end. Stock/
> ledger/picklists in inventory, and the `in_fulfillment`→`fulfilled`
> transitions in order, remain future work.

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
│   └── versions/           # 0001_user_auth … 0006_inventory_warehouses
├── tests/
│   ├── conftest.py         # in-memory SQLite fixtures (engine/db_session/client/seeded_db)
│   ├── test_health.py      # sample tests for /health and /
│   ├── test_auth.py
│   ├── test_orders.py
│   └── test_inventory.py
└── app/
    ├── __init__.py
    ├── main.py             # create_app(): mounts routers, registers event handlers + startup seed
    ├── core/
    │   ├── config.py       # Settings (env-driven): app_name, environment, database_url, jwt_*
    │   ├── database.py     # engine, SessionLocal, Base (DeclarativeBase), get_db()
    │   └── security.py     # password hashing (bcrypt) + JWT encode/decode (pyjwt)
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

`user_auth` additionally has `dependencies.py` — FastAPI-specific auth
dependencies (`get_current_user`, `require_permission`), kept out of
`service.py` so that file stays framework-agnostic like every other module's.

## 5. Modules

| Module | Responsibility | API prefix | Owned tables (stock/ledger/picklists still planned) | Publishes | Subscribes |
|--------|----------------|-----------|------------------------|-----------|------------|
| `user_auth` | Users, dealers, roles, authentication/authorization | `/api/v1/auth` | users, roles, permissions, user_roles, role_permissions, refresh_tokens, user_warehouse_access, dealers | — | — |
| `catalog` | SKUs + attributes (name, size, description), images, categories | `/api/v1/catalog` | skus, sku_images, categories | — | — |
| `order` | Order creation, status lifecycle, links to dealer & SKUs | `/api/v1/orders` | orders, order_items, order_status_history | `OrderSubmitted`, `OrderApproved`, `OrderRejected`, `OrderCancelled`, `OrderStatusChanged` | — |
| `inventory` | Warehouses (implemented); stock, ledger, locations, picklists, stock movement (still planned) | `/api/v1/inventory` | warehouses; stock, inventory_transactions (ledger), locations, picklists, picklist_items still planned | `TransferInCompleted`, `PicklistGenerated`, `PickingCompleted` | — |
| `assignment` | Auto-assign work (the single job queue) to free workers | `/api/v1/assignment` | jobs, job_status_history, worker_availability, allocation_policies | `JobCreated`, `JobAssigned`, `JobCompleted` | `TransferInCompleted`, `PicklistGenerated`, `PickingCompleted` |

`user_auth`, `order`, and `inventory`'s warehouse endpoints now have real
implementations (see §11/§12/§16 below). `catalog` and `assignment` still
only expose the `GET <prefix>` module-status stub beyond their schemas.

### Domain enums already defined
- `user_auth/constants.py` → `UserStatus`, `DealerStatus`, `PermissionCode` (RBAC catalog) + `DEFAULT_ROLE_PERMISSIONS`.
- `order/constants.py` → `OrderStatus` (submitted/approved/rejected/in_fulfillment/partially_fulfilled/fulfilled/cancelled), `OrderItemStatus` (pending/fulfilled/partially_fulfilled/short/cancelled).
- `inventory/constants.py` → `MovementType` (receipt/pick/adjustment/transfer/return). Picklist statuses come with the inventory module.
- `assignment/constants.py` → `JobType`, `JobStatus`, `JobSource`, `AvailabilityStatus` + `JOB_TYPE_PERMISSION`.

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

## 11. Data model — user_auth (implemented)

Migration: `alembic/versions/0001_user_auth_schema.py` (rev `0001_user_auth`).
RBAC catalog: `app/modules/user_auth/constants.py`. Idempotent seed of built-in
permissions/roles: `app/modules/user_auth/bootstrap.py` → `seed_rbac(db)`.

**Two kinds of people:**
- **users** — log into the app (username/email + `password_hash`, JWT). Hold roles.
- **dealers** — customers/partners that orders are placed FOR. No login; master data.

**Tables (8):**

| Table | Purpose |
|-------|---------|
| `users` | App users: username, email, password_hash, full_name, phone, status (`pending`/`active`/`blocked`), last_login_at |
| `roles` | Role definitions; `is_system` flag protects built-ins |
| `permissions` | Granular permission codes `<module>:<action>` (e.g. `order:read`) |
| `user_roles` | M2M users↔roles → **a user can hold multiple roles** |
| `role_permissions` | M2M roles↔permissions |
| `refresh_tokens` | Hashed refresh tokens → rotation, revoke, multi-device logout |
| `user_warehouse_access` | Row-level scoping: which warehouses a user sees (`warehouse_id` is a cross-module ID — **no FK**) |
| `dealers` | dealer_code (unique), name, email, phone, town, address, gstin, status |

All FKs stay within the module; PKs are BigInteger; timestamps are TIMESTAMPTZ;
statuses are VARCHAR backed by app-level `StrEnum`s (`UserStatus`, `DealerStatus`).

**How role-based visibility works (the requirement):**
1. **Actions/features** — a user's *effective permissions* = the **union of
   permissions across all their roles** (`user_roles`→`role_permissions`→
   `permissions`). Resolved at login, carried in JWT claims, checked per endpoint.
2. **Data rows** — `user_warehouse_access` limits which warehouse's data a user
   sees. The `warehouse:all` permission bypasses the filter (admin/manager).

**Finalised design decisions:**
- Multiple roles per user (v1 had a single `role` string).
- Permission-table RBAC, not hardcoded role flags (add capabilities w/o migration).
- `refresh_tokens` table, not a JWT blocklist.
- Warehouse-only scoping; dropped v1's separate `company` concept.

**Seeded built-in roles:** `admin` (all 18 perms), `manager`, `picker`, `packer`,
`dispatcher`, `viewer` — see `DEFAULT_ROLE_PERMISSIONS` in `constants.py`.
(Permission codes include `inventory:stack`, used by stacking jobs.)

**Auth flow (implemented):** `app/core/security.py` has password hashing
(bcrypt) and JWT encode/decode (pyjwt, HS256). `POST /api/v1/auth/login` and
`/refresh` issue an access token (permissions embedded in claims) + a refresh
token (only its SHA-256 hash is stored in `refresh_tokens`; refresh rotates —
old token is revoked when a new one is issued). `app/modules/user_auth/dependencies.py`
provides `get_current_user` (decodes the bearer token; re-queries warehouse
access live so scoping changes apply immediately, while permissions are fixed
until next login/refresh) and `require_permission(code)` for route guards.
`POST /auth/users` and `/auth/dealers` are minimal admin-gated creation
endpoints (`user:manage`/`dealer:manage`). Since a fresh DB has no user with
any permission, `bootstrap.seed_first_admin(db)` creates one admin from
`FIRST_ADMIN_USERNAME`/`EMAIL`/`PASSWORD` env vars (no-op once any user
exists) — called alongside `seed_rbac` from a FastAPI startup event in
`app/main.py` (deferred to the startup event, not run at import time, so
importing the app in tests doesn't require a live database).

## 12. Data model — order (implemented)

Migration: `alembic/versions/0002_order_schema.py` (rev `0002_order`, after `0001_user_auth`).

**Flow:** a sales rep (a `user`) visits a dealer, notes SKUs + quantities, and
places an order. The order is the dealer's **demand** — created already
`submitted`, it sits in a queue for a **manager to approve (whole-order)**. Only
on approval does the **inventory** module generate a **picklist** from real stock
+ picker availability; that picklist lives in inventory, may differ from the
order, and is coordinated via events. **The order schema has no inventory/picklist FK.**

**Tables (3):**

| Table | Purpose |
|-------|---------|
| `orders` | order_number (unique), dealer_id, created_by (rep), warehouse_id, status, approved_by/approved_at, rejection_reason, notes, submitted_at, expected_delivery_date, total_amount (reserved) |
| `order_items` | order_id (FK), sku_id, sku_code/product_name/uom (snapshots), quantity_requested, quantity_fulfilled (synced from inventory), unit_price/line_total (reserved), status |
| `order_status_history` | order_id (FK), from_status, to_status, changed_by, note, changed_at — full audit trail |

**Order status:** `submitted` → `approved` | `rejected` → `in_fulfillment` →
`fulfilled` | `partially_fulfilled`; `cancelled` from most states. (No `draft`.)
**Item status:** `pending` → `fulfilled` | `partially_fulfilled` | `short` |
`cancelled` (fulfillment outcomes synced from the inventory picklist).

**Cross-module references (plain IDs, no FK):** dealer_id → user_auth.dealers;
created_by/approved_by → user_auth.users; warehouse_id → master/inventory;
sku_id → catalog.skus. Only `order_id` FKs are within the module.

**Events published:** `OrderSubmitted`, `OrderApproved` (the trigger for the
inventory picklist + assignment), `OrderRejected`, `OrderCancelled`,
`OrderStatusChanged`. The `assignment` module subscribes to `OrderApproved`.

**Finalised decisions:** whole-order approval (no per-item qty adjustment); no
draft stage (created `submitted`); status-history table kept; quantities only
(price columns reserved/nullable).

**API (implemented):** `POST /api/v1/orders` (create — validates dealer via
`user_auth.service.dealer_exists`, warehouse via `inventory.service.warehouse_exists`,
each SKU via `catalog.service.get_sku`, snapshotting sku_code/name/uom onto the
order item), `GET /orders/list` (filterable by status/dealer_id, warehouse-scoped
per the caller's `user_warehouse_access` unless they hold `warehouse:all`),
`GET /orders/{id}` (detail with items), `POST /orders/{id}/{approve,reject,cancel}`.
`order_number` is `ORD-{order_id:06d}`, assigned after `db.flush()` — safe
under concurrent inserts since `order_id` assignment is atomic at the DB level,
with no counter table or extra locking needed.

**Known simplification:** approve/reject/cancel all require the same
`order:write` permission as create — there is no separate `order:approve`
code. This is intentional, not an oversight: no such code exists in the
seeded RBAC catalog, and splitting it later is a pure data change (add an
enum value, reseed, reassign to specific roles) with zero migration impact.

## 13. Data model — assignment (implemented)

Migration: `alembic/versions/0003_assignment_schema.py` (rev `0003_assignment`).

The assignment module owns the **single warehouse work queue**. Every unit of
work — stacking, picking, packing, putaway, stock-move — is one row in `jobs`
with a `job_type`, created reactively from events other modules emit, then
dispatched to a free, eligible worker. (This replaces the earlier "warehouse_tasks"
idea — there is one queue, and it lives here.)

**Tables (4):**

| Table | Purpose |
|-------|---------|
| `jobs` | job_type, status, `source_type`+`source_id` (polymorphic no-FK pointer to picklist/order/transfer), warehouse_id, priority, assigned_to/assigned_by/assigned_at, started_at, completed_at, notes |
| `job_status_history` | full audit trail of transitions (incl. assignment changes) |
| `worker_availability` | one row per worker: status (available/busy/offline), warehouse_id, active_job_id, last_seen_at |
| `allocation_policies` | per-warehouse workforce mix: job_type + weight + optional time window (start_time/end_time, days_of_week) + is_active |

**Workforce allocation (ratios / time-of-day):** `jobs.priority` is per-job
urgency; `allocation_policies` is the separate policy for *which mix of job types*
the workforce should work. One model expresses both: `(picking,70)`+`(stacking,30)`
all-day = a 70/30 split; weights scoped to time windows = time-of-day priority
(e.g. picking 09:00–13:00, stacking 13:00–17:00). The engine assigns a free
multi-skilled worker the eligible type **most behind its target share**
(target = weight ÷ Σ active weights), measuring the recent actual split from the
`jobs` table — so it converges to the configured ratio with no extra counters.
This biases *which* eligible job type a worker gets; it never overrides RBAC
eligibility.

**Job lifecycle:** `pending` (queued) → `assigned` → `in_progress` → `completed`;
`cancelled` from most states.

**How jobs are created (event-driven):**

| Trigger event (from) | job_type | source_type → source_id |
|---|---|---|
| `TransferInCompleted` (inventory) | stacking | transfer → transfer_id |
| `PicklistGenerated` (inventory) | picking | picklist → picklist_id |
| `PickingCompleted` (inventory) | packing | order → order_id |
| manual (supervisor) | any | manual → null |

**Who gets a job:** eligibility = the RBAC permission mapped to the job_type
(`JOB_TYPE_PERMISSION`: stacking→`inventory:stack`, picking→`inventory:pick`,
packing→`inventory:pack`, putaway→`inventory:putaway`, stock_move→`inventory:move`)
plus warehouse access — resolved via `user_auth.service`. Availability = a worker
whose `worker_availability` row is `available`. No free worker → job stays `pending`.

**Events published:** `JobCreated`, `JobAssigned`, `JobCompleted`.

**Picklist** lives in the **inventory** module (`picklists` + `picklist_items`),
to be built with that module; a picking job points at it via `source_id`.

**Finalised decisions:** single unified jobs table; explicit `worker_availability`
table; `job_status_history` kept; picklist deferred to inventory; added
`inventory:stack` to the RBAC catalog (admin + manager).

## 14. Data model — catalog (implemented)

Migration: `alembic/versions/0005_catalog_schema.py` (rev `0005_catalog`).

Catalog is product master data. A **SKU** is a sellable item (flat model — no
product/variant split). Other modules reference a SKU by plain `sku_id`;
`order_items` snapshot `sku_code`/`name`/`uom` at order time. **Stock levels are
NOT here** — they belong to the inventory module.

**Tables (3):**

| Table | Purpose |
|-------|---------|
| `skus` | sku_code (unique), name, description, nickname, category_id, uom, size, weight, barcode (unique, for scanning), hsn_code, price, is_active |
| `categories` | name (unique), parent_id (self-FK → optional hierarchy), description, is_active |
| `sku_images` | sku_id (FK), url (S3 object), alt_text, is_primary, sort_order — multiple images per SKU |

**Cross-module references:** none outward. Within-module FKs only:
`skus.category_id → categories`, `sku_images.sku_id → skus`,
`categories.parent_id → categories`.

**Decisions:** flat SKU model (matches v1's `product`); optional category tree via
`parent_id`; multiple images per SKU (S3 URLs); `uom` is free-form text; price is
a reference/MRP (nullable). No domain enums (status is the `is_active` boolean).

## 15. Data model — inventory (warehouses + stock tracking)

Migrations: `0006_inventory_warehouses.py` (warehouses) and
`0007_inventory_stock.py` (stock + ledger), after `0005_catalog`.

**Tables (3):**

| Table | Purpose |
|-------|---------|
| `warehouses` | code (unique), name, address, is_active, timestamps |
| `stock` | current on-hand qty of one SKU in one warehouse — `(warehouse_id, sku_id)` unique, `quantity`, `version` (optimistic-lock counter). Derived state. |
| `inventory_transactions` | append-only ledger — one immutable row per stock movement: `movement_type` (receipt/pick/adjustment/transfer/return), signed `quantity_delta`, `quantity_after`, soft `reference_type`/`reference_id`, unique `idempotency_key`, `created_by`, notes. **Source of truth.** |

**Correctness model (see `inventory.service`):** `inventory_transactions` is the
append-only source of truth; `stock` is a derived fast-read materialisation
updated in the SAME transaction as the ledger insert. `_apply_movement` locks
the stock row (`SELECT ... FOR UPDATE`, savepoint handles the create-race),
rejects any change that would take on-hand below zero (`InsufficientStock`),
and honours an optional `idempotency_key` (a repeated key is a no-op returning
the original ledger row — guards double-submitted receipts).

**API (warehouses):** `GET/POST /api/v1/inventory/warehouses` (read gated
`inventory:read`, create gated `warehouse:all`).

**API (stock):** `POST /inventory/stock/receive` (incoming from Ebco),
`POST /inventory/stock/adjust` (signed correction) — both gated `inventory:move`;
`GET /inventory/stock` (+ `?warehouse_id=`), `GET /inventory/stock/{wh}/{sku}`,
`GET /inventory/transactions` (ledger, filterable) — all gated `inventory:read`.
Service exposes `warehouse_exists`/`get_stock`/`get_on_hand`/`list_stock`/
`receive_stock`/`adjust_stock` for other modules.

**Permission note:** stock-changing ops reuse `inventory:move` (held by
admin/manager/dispatcher) — no dedicated `inventory:receive` code exists;
splitting later is a pure RBAC data change. Consistent with the `order:write`
decision (§12).

**Picklists / fulfilment (migration 0008 — `picklists`, `picklist_items`):**
Approving an order (`order.service.approve_order`) generates a picklist in the
SAME transaction (one line per order item, status `pending`) via
`inventory.service.generate_picklist`; `PicklistGenerated` is published for
audit/assignment. `inventory.service.complete_picklist` confirms picking:
draws down stock (`_apply_movement` with `MovementType.PICK`, negative delta,
`commit=False` per item), marks the picklist completed, and calls
`order.service.apply_fulfillment` (lazy import — avoids the module-load cycle
since order.service imports inventory.service at top) to set each
`order_items.quantity_fulfilled` + the order status to `fulfilled` (all picked)
or `partially_fulfilled` (any shortfall) — all one transaction. Then publishes
`PickingCompleted`. Endpoints: `GET /inventory/picklists[?order_id=]`,
`GET /inventory/picklists/{id}`, `POST /inventory/picklists/generate`
(`inventory:move`), `POST /inventory/picklists/{id}/complete` (`inventory:pick`).

**Design note:** the approve→picklist→fulfil path is synchronous + atomic via
direct `service.py` calls (not the pure event choreography the original design
sketched) — chosen for reliability/atomicity in the monolith. Events are still
published so the flow can become truly async on a future service split. No
stock reservation at approval time (checked/drawn down at pick).

**Still to build:** `locations` (bin-level storage); multi-picklist / partial
picking over time (`in_fulfillment` intermediate status is reserved for this);
the worker-assignment engine (jobs) that would turn `PicklistGenerated` into an
assigned picking job — `assignment.handlers` still just logs these events.

## 16. Current status

- ✅ Scaffold: FastAPI app, config, DB session, Alembic, Docker, health checks, tests.
- ✅ 5 module skeletons with routers, service/models/schemas stubs, enums, events.
- ✅ Event bus + assignment event subscriptions wired at startup.
- ✅ `user_auth` schema: models + migration `0001_user_auth` + RBAC seed (validated on SQLite: migration up/down OK, seed idempotent).
- ✅ `order` schema: models + migration `0002_order` (orders, order_items, order_status_history).
- ✅ `assignment` schema: models + migrations `0003_assignment` (jobs unified work queue, job_status_history, worker_availability) + `0004_allocation` (allocation_policies: per-warehouse ratio/time-of-day mix); inventory emits TransferInCompleted/PicklistGenerated/PickingCompleted → assignment creates jobs (validated on SQLite: chain 0001→0004 up/down OK).
- ✅ `catalog` schema: models + migration `0005_catalog` (skus, categories, sku_images) (validated on SQLite: chain 0001→0005 up/down OK).
- ✅ `inventory`: `warehouses` (0006) + `stock`/`inventory_transactions` (0007) + `picklists`/`picklist_items` (0008). Receive/adjust/view stock + append-only ledger (atomic, negative-stock guard, idempotency); order fulfilment loop (approve→picklist→pick→stock draw-down→fulfilled). Locations still to build.
- ✅ `user_auth` auth flow: password hashing (bcrypt) + JWT login/refresh (rotation) + `get_current_user`/`require_permission` dependencies; admin-gated user/dealer creation; first-admin bootstrap (from Settings — env vars or `.env`).
- ✅ `order` APIs: create / approve (generates picklist) / reject / cancel / list (warehouse-scoped) / get, each publishing its event. Fulfilment reaches `fulfilled`/`partially_fulfilled` via inventory pick completion (`apply_fulfillment`).
- ✅ `catalog` APIs: create/list/get/update SKUs + create/list categories (`catalog:read`/`catalog:manage`).
- ✅ Test suite: `tests/conftest.py` (in-memory SQLite fixtures) + `test_orders.py`, `test_auth.py`, `test_inventory.py`, `test_catalog.py`, `test_stock.py`, `test_fulfillment.py` — **63 tests**, alongside `test_health.py`.
- ✅ Web UI (`app/web/index.html`, served at `/app`): login, overview KPIs, orders (create/approve/reject/cancel/**fulfil**), stock (receive/adjust), products, dealers, warehouses.
- ✅ Running live: Docker Postgres + `alembic upgrade head` (chain 0001→0007) + uvicorn; admin login working.
- ⬜ `inventory`: `locations`, `picklists`/`picklist_items` + the order-approval → picklist → picking-job event flow still to build — blocks `order`'s `in_fulfillment`→`fulfilled` transitions and `assignment`'s job-creation TODOs in `handlers.py`. (Stock decrement on pick will reuse `_apply_movement` with a negative delta.)
- ⬜ `assignment` still only exposes its module-status stub beyond schema — no job-assignment engine logic yet.
- ⬜ Purchase orders placed *with* Ebco (a future `procurement` module) — not started. Receiving against a PO will call `inventory.service.receive_stock` with `reference_type="purchase_order"`.
- ⬜ Status/reporting dashboard — not started.
- ⬜ No frontend yet (API only). ⬜ No AWS IaC (Terraform/CDK) yet. ⬜ No async worker (SQS) yet.

### Suggested next steps
1. `procurement` module — purchase orders placed with Ebco (draft → sent → partially received → closed), calling `inventory.service.receive_stock` (with `reference_type="purchase_order"`) on receipt. This is the replenishment side of the business.
2. Status/reporting dashboard — richer read-only aggregation / low-stock alerts across `order`/`inventory`.
3. Edit/deactivate flows in the UI (warehouses/dealers/products currently create+list only; edits need direct DB updates today).
4. `assignment` engine — turn `PicklistGenerated` into an assigned picking job for a worker (jobs schema already exists).
