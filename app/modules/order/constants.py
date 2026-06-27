"""Order domain constants."""

from enum import StrEnum


class OrderStatus(StrEnum):
    """Order lifecycle states. Refine as the workflow is built out."""

    OPEN = "open"
    PICKING = "picking"
    PACKED = "packed"
    DISPATCHED = "dispatched"
    DELIVERED = "delivered"
    CANCELLED = "cancelled"
