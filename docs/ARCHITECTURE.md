# WMS v2 Backend — Architecture

A **modular monolith**: one deployable FastAPI app today, structured so each
module can be extracted into its own service when scale demands it — with
minimal code change.

> For what's actually implemented vs. still a schema/stub, see
> [AI_CONTEXT.md](../AI_CONTEXT.md) §16 (Current status) — this file describes
> the durable design, not a point-in-time build status.

## Modules

| Module | Responsibility | API prefix | Future service |
|--------|----------------|------------|----------------|
| `user_auth` | Users, dealers, roles, authentication/authorization | `/api/v1/auth` | Identity & Partner |
| `catalog` | SKUs, images, size/description and other product attributes | `/api/v1/catalog` | Catalog |
| `order` | Order creation, status lifecycle, links to dealer & SKUs | `/api/v1/orders` | Order |
| `inventory` | Picking, packing, stacking, stock movement, locations, tasks | `/api/v1/inventory` | Inventory & Fulfillment |
| `assignment` | Auto-assign work to free workers based on orders/tasks | `/api/v1/assignment` | Assignment / Orchestration |

## Module anatomy

Every module under `app/modules/<name>/` follows the same shape:

```
__init__.py    # module docstring: responsibility + future boundary
router.py      # APIRouter (HTTP surface) — mounted in app/main.py
service.py     # public business logic = the module's API to other modules
models.py      # SQLAlchemy models (tables OWNED by this module)
schemas.py     # Pydantic request/response models
constants.py   # enums/constants (where useful)
events.py      # domain events this module PUBLISHES (where useful)
handlers.py    # event subscriptions this module REACTS to (where useful)
```

## The rules that keep modules splittable

1. **A module owns its tables.** No other module reads/writes them directly.
2. **No cross-module foreign keys.** Reference other modules' rows by plain ID
   columns (e.g. `order.dealer_id`), and validate via the owner's `service.py`.
   This is what lets each module move to its own database later.
3. **Talk through `service.py`, not internals.** Importing another module's
   `models`/`schemas` is forbidden; call its public service functions. Today
   that's an in-process call; after extraction it's an HTTP/RPC call with the
   same signature.
4. **Prefer events for reactions.** When module A should *react* to something in
   module B, B publishes a domain event and A subscribes — B must not import A.
   Example: `order` publishes `OrderStatusChanged`; `assignment` reacts.

## Event bus

`app/shared/events.py` provides a process-wide `event_bus` (publish/subscribe).

- **Publish:** `event_bus.publish(OrderStatusChanged(order_id, old, new))`
- **Subscribe:** done in each module's `handlers.py`, registered at startup via
  `register_handlers()` (called in `app/main.py`).

When a module becomes a separate service, swap the in-process bus for **AWS
SNS/SQS** (or Kafka). Publishers and subscribers keep the same event contracts;
only the transport changes.

```
order.service ──publish──> event_bus ──notify──> assignment.handlers
                              ▲
        (later: SNS/SQS replaces this in-process bus)
```

## Extraction path (when a module needs to scale out)

1. Give the module its own database/schema (it already avoids cross-module FKs).
2. Replace direct `service.py` calls into it with an HTTP/RPC client (same
   function signatures, so callers barely change).
3. Replace its event publish/subscribe with the message broker.
4. Deploy it as a separate Fargate service behind the same ALB / API gateway.

Because the boundaries are enforced from day one, this is mechanical rather than
a rewrite.
