"""assignment module.

Responsibility:
    - Auto-assignment engine: react to orders/tasks and assign work to free
      workers (e.g. when an order needs picking, find a free picker and assign).
    - Worker availability / workload tracking and assignment rules.

Owned tables: assignments, assignment_rules, worker_availability, ...

Reacts to domain events (OrderStatusChanged, inventory TaskCreated, ...) via the
event bus — see handlers.py. To decide "who is free" it calls the public service
layers of user_auth (workers) and inventory (tasks); it never touches their
internals.

Future service boundary: "Assignment / Orchestration Service".
"""
