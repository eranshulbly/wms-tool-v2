"""Event subscriptions for the assignment module.

This is where auto-assignment is triggered: the module listens for relevant
domain events and kicks off assignment logic. `register_handlers()` is called
once at app startup (see app/main.py).

Flow: order approved → inventory generates a picklist → picking TaskCreated →
assignment finds a free picker and assigns it.

When assignment becomes its own service, these handlers become message-queue
consumers instead of in-process subscribers — the logic stays the same.
"""

import logging

from app.modules.inventory.events import TaskCreated
from app.modules.order.events import OrderApproved
from app.shared.events import event_bus

logger = logging.getLogger(__name__)


def on_order_approved(event: OrderApproved) -> None:
    """Order approved by a manager — fulfillment (picklist) can begin."""
    logger.info(
        "assignment received OrderApproved: order=%s approved_by=%s",
        event.order_id, event.approved_by,
    )
    # TODO: inventory generates the picklist; assignment reacts to the resulting tasks.


def on_task_created(event: TaskCreated) -> None:
    """When a warehouse task is created, find a free worker and assign it."""
    logger.info(
        "assignment received TaskCreated: task=%s type=%s",
        event.task_id, event.task_type,
    )
    # TODO: call assignment.service to assign this task.


def register_handlers() -> None:
    """Subscribe all assignment handlers to the event bus."""
    event_bus.subscribe(OrderApproved, on_order_approved)
    event_bus.subscribe(TaskCreated, on_task_created)
