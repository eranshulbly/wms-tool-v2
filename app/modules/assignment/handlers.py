"""Event subscriptions for the assignment module — where jobs are auto-created.

The assignment module listens for domain events from other modules and turns each
into a job in the single work queue, then dispatches it to a free, eligible worker.

    inventory.TransferInCompleted → stacking job
    inventory.PicklistGenerated   → picking job
    inventory.PickingCompleted    → packing job

`register_handlers()` is called once at app startup (see app/main.py). When
assignment becomes its own service, these become message-queue consumers.
"""

import logging

from app.modules.inventory.events import (
    PickingCompleted,
    PicklistGenerated,
    TransferInCompleted,
)
from app.shared.events import event_bus

logger = logging.getLogger(__name__)


def on_transfer_in_completed(event: TransferInCompleted) -> None:
    logger.info(
        "assignment: TransferInCompleted transfer=%s wh=%s → create stacking job",
        event.transfer_id, event.warehouse_id,
    )
    # TODO: assignment.service.create_job(STACKING, source=TRANSFER, source_id=transfer_id, ...)


def on_picklist_generated(event: PicklistGenerated) -> None:
    logger.info(
        "assignment: PicklistGenerated picklist=%s order=%s wh=%s → create picking job",
        event.picklist_id, event.order_id, event.warehouse_id,
    )
    # TODO: assignment.service.create_job(PICKING, source=PICKLIST, source_id=picklist_id, ...)


def on_picking_completed(event: PickingCompleted) -> None:
    logger.info(
        "assignment: PickingCompleted picklist=%s order=%s wh=%s → create packing job",
        event.picklist_id, event.order_id, event.warehouse_id,
    )
    # TODO: assignment.service.create_job(PACKING, source=ORDER, source_id=order_id, ...)


def register_handlers() -> None:
    """Subscribe all assignment handlers to the event bus."""
    event_bus.subscribe(TransferInCompleted, on_transfer_in_completed)
    event_bus.subscribe(PicklistGenerated, on_picklist_generated)
    event_bus.subscribe(PickingCompleted, on_picking_completed)
