"""Event subscriptions for the assignment module.

This is where auto-assignment is triggered: the module listens for relevant
domain events and kicks off assignment logic. `register_handlers()` is called
once at app startup (see app/main.py).

When assignment becomes its own service, these handlers become message-queue
consumers instead of in-process subscribers — the logic stays the same.
"""

import logging

from app.modules.order.events import OrderStatusChanged
from app.modules.inventory.events import TaskCreated
from app.shared.events import event_bus

logger = logging.getLogger(__name__)


def on_order_status_changed(event: OrderStatusChanged) -> None:
    """E.g. when an order moves to 'picking', auto-assign a free picker."""
    logger.info(
        "assignment received OrderStatusChanged: order=%s %s -> %s",
        event.order_id, event.old_status, event.new_status,
    )
    # TODO: call assignment.service to assign work based on the new status.


def on_task_created(event: TaskCreated) -> None:
    """When a warehouse task is created, find a free worker and assign it."""
    logger.info(
        "assignment received TaskCreated: task=%s type=%s",
        event.task_id, event.task_type,
    )
    # TODO: call assignment.service to assign this task.


def register_handlers() -> None:
    """Subscribe all assignment handlers to the event bus."""
    event_bus.subscribe(OrderStatusChanged, on_order_status_changed)
    event_bus.subscribe(TaskCreated, on_task_created)
