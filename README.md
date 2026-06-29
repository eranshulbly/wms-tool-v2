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

## Database schema (ER diagrams)

The DB is organized by module (a modular monolith). **Foreign keys exist only
within a module** (solid relationships below). References that cross module
boundaries are stored as plain ID columns with **no FK** (validated in the
service layer) so modules can later be split into separate services — these are
listed in the "cross-module references" table at the end.

Implemented so far: `user_auth`, `catalog`, `order`, `assignment`. The
`inventory` module (stock, ledger, locations, picklists) is not built yet.

### `user_auth` — users, dealers, roles & RBAC

```mermaid
erDiagram
    users ||--o{ user_roles : has
    roles ||--o{ user_roles : assigned_to
    roles ||--o{ role_permissions : grants
    permissions ||--o{ role_permissions : granted_by
    users ||--o{ refresh_tokens : owns
    users ||--o{ user_warehouse_access : scoped_to

    users {
        bigint user_id PK
        varchar username UK
        varchar email UK
        varchar password_hash
        varchar full_name
        varchar phone
        varchar status "pending|active|blocked"
        timestamptz last_login_at
        timestamptz created_at
        timestamptz updated_at
    }
    roles {
        bigint role_id PK
        varchar name UK
        varchar description
        boolean is_system
    }
    permissions {
        bigint permission_id PK
        varchar code UK "e.g. order:read"
        varchar description
    }
    user_roles {
        bigint user_id PK,FK
        bigint role_id PK,FK
        bigint assigned_by
        timestamptz assigned_at
    }
    role_permissions {
        bigint role_id PK,FK
        bigint permission_id PK,FK
    }
    refresh_tokens {
        bigint id PK
        bigint user_id FK
        varchar token_hash UK "hash only"
        timestamptz expires_at
        timestamptz revoked_at
        varchar user_agent
    }
    user_warehouse_access {
        bigint id PK
        bigint user_id FK
        bigint warehouse_id "→ inventory (no FK)"
    }
    dealers {
        bigint dealer_id PK
        varchar dealer_code UK
        varchar name
        varchar email
        varchar phone
        varchar town
        text address
        varchar gstin
        varchar status "active|inactive"
    }
```

`dealers` is standalone master data (customers orders are placed for — they do
not log in).

### `catalog` — SKUs, categories, images

```mermaid
erDiagram
    categories ||--o{ skus : classifies
    categories ||--o{ categories : parent_of
    skus ||--o{ sku_images : has

    categories {
        bigint category_id PK
        varchar name UK
        bigint parent_id FK "self, optional hierarchy"
        varchar description
        boolean is_active
    }
    skus {
        bigint sku_id PK
        varchar sku_code UK
        varchar name
        text description
        varchar nickname
        bigint category_id FK
        varchar uom "pcs|box|kg…"
        varchar size
        numeric weight
        varchar barcode UK
        varchar hsn_code
        numeric price
        boolean is_active
    }
    sku_images {
        bigint image_id PK
        bigint sku_id FK
        varchar url "S3 object"
        varchar alt_text
        boolean is_primary
        int sort_order
    }
```

### `order` — dealer demand & approval

```mermaid
erDiagram
    orders ||--o{ order_items : contains
    orders ||--o{ order_status_history : tracks

    orders {
        bigint order_id PK
        varchar order_number UK
        bigint dealer_id "→ user_auth.dealers (no FK)"
        bigint created_by "sales rep → users (no FK)"
        bigint warehouse_id "→ inventory (no FK)"
        varchar status "submitted→approved/rejected→…"
        bigint approved_by
        timestamptz approved_at
        varchar rejection_reason
        text notes
        timestamptz submitted_at
        date expected_delivery_date
        numeric total_amount "reserved"
    }
    order_items {
        bigint order_item_id PK
        bigint order_id FK
        bigint sku_id "→ catalog.skus (no FK)"
        varchar sku_code "snapshot"
        varchar product_name "snapshot"
        varchar uom
        int quantity_requested
        int quantity_fulfilled "synced from inventory"
        numeric unit_price "reserved"
        numeric line_total "reserved"
        varchar status "pending|fulfilled|partially_fulfilled|short|cancelled"
    }
    order_status_history {
        bigint id PK
        bigint order_id FK
        varchar from_status
        varchar to_status
        bigint changed_by
        varchar note
        timestamptz changed_at
    }
```

### `assignment` — the work queue (jobs) & allocation

```mermaid
erDiagram
    jobs ||--o{ job_status_history : tracks

    jobs {
        bigint job_id PK
        varchar job_type "stacking|picking|packing|putaway|stock_move"
        varchar status "pending|assigned|in_progress|completed|cancelled"
        varchar source_type "picklist|transfer|order|stock_move|manual"
        bigint source_id "id in source module (no FK)"
        bigint warehouse_id
        int priority
        bigint assigned_to "worker → users (no FK)"
        bigint assigned_by
        timestamptz assigned_at
        timestamptz started_at
        timestamptz completed_at
        text notes
    }
    job_status_history {
        bigint id PK
        bigint job_id FK
        varchar from_status
        varchar to_status
        bigint changed_by
        varchar note
        timestamptz changed_at
    }
    worker_availability {
        bigint id PK
        bigint user_id UK "→ users (no FK)"
        bigint warehouse_id
        varchar status "available|busy|offline"
        bigint active_job_id
        timestamptz last_seen_at
    }
    allocation_policies {
        bigint policy_id PK
        bigint warehouse_id
        varchar job_type
        int weight "e.g. 70 / 30"
        time start_time "null = all day"
        time end_time
        varchar days_of_week
        boolean is_active
    }
```

`worker_availability` and `allocation_policies` have no FK to `jobs` — the engine
relates them by id at query time.

### Cross-module references (plain IDs, no foreign keys)

| From | Column | Logically points to |
|------|--------|---------------------|
| `order.orders` | `dealer_id` | `user_auth.dealers` |
| `order.orders` | `created_by`, `approved_by` | `user_auth.users` |
| `order.orders` | `warehouse_id` | inventory/master (warehouse) |
| `order.order_items` | `sku_id` | `catalog.skus` |
| `assignment.jobs` | `assigned_to` | `user_auth.users` |
| `assignment.jobs` | `warehouse_id` | inventory/master (warehouse) |
| `assignment.jobs` | `source_id` | `inventory.picklists` / `order.orders` / inventory transfer (per `source_type`) |
| `assignment.worker_availability` | `user_id` | `user_auth.users` |
| `assignment.allocation_policies` | `warehouse_id` | inventory/master (warehouse) |
| `user_auth.user_warehouse_access` | `warehouse_id` | inventory/master (warehouse) |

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
