"""assignment module.

Responsibility:
    - Auto-assignment engine: react to orders/tasks and assign work to free
      workers (e.g. when an order needs picking, find a free picker and assign).
    - Worker availability / workload tracking and assignment rules.

Owned tables: jobs, job_status_history, worker_availability, allocation_policies

`jobs` is the single warehouse work queue. Jobs are created reactively from
domain events (inventory.TransferInCompleted → stacking, inventory.PicklistGenerated
→ picking, inventory.PickingCompleted → packing, ...) — see handlers.py — and
dispatched to free, eligible workers. Eligibility comes from RBAC in user_auth
(permission per job_type + warehouse access); availability from worker_availability.

Future service boundary: "Assignment / Orchestration Service".
"""
