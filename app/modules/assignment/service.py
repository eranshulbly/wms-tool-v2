"""Public business logic for the assignment module — the auto-assignment engine.

Typical flow (to be implemented):
    1. A trigger arrives (event handler in handlers.py, or a manual API call).
    2. Determine the task that needs doing (e.g. picking for a new order).
    3. Ask user_auth.service for free workers with the right role.
    4. Pick one per the assignment rules (round-robin, least-loaded, ...).
    5. Ask inventory.service to assign the task to that worker.

It orchestrates other modules through their public service layers only.
"""

# Define service functions/classes here as features are built, e.g.:
#
# def assign_picking_for_order(db, order_id: int) -> ...: ...
# def rebalance(db) -> ...: ...
