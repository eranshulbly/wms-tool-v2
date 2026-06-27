"""Order domain constants."""

from enum import StrEnum


class OrderStatus(StrEnum):
    """Order lifecycle. Orders are created already SUBMITTED (no draft stage).

    submitted → approved | rejected
    approved  → in_fulfillment → fulfilled | partially_fulfilled
    (cancellable from most states)
    """

    SUBMITTED = "submitted"          # placed by sales rep, waiting in approval queue
    APPROVED = "approved"            # manager approved; picklist generation can begin
    REJECTED = "rejected"            # manager rejected
    IN_FULFILLMENT = "in_fulfillment"  # picklist generated, picking/packing underway
    PARTIALLY_FULFILLED = "partially_fulfilled"
    FULFILLED = "fulfilled"
    CANCELLED = "cancelled"


class OrderItemStatus(StrEnum):
    """Per-line status. Starts PENDING; fulfillment outcomes are synced from the
    inventory module's picklist (which may differ from what was requested)."""

    PENDING = "pending"
    FULFILLED = "fulfilled"
    PARTIALLY_FULFILLED = "partially_fulfilled"
    SHORT = "short"                  # nothing/insufficient stock could be picked
    CANCELLED = "cancelled"
