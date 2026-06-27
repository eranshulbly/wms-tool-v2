"""Inventory domain constants."""

from enum import StrEnum


class TaskType(StrEnum):
    """Types of warehouse task a worker can be assigned."""

    PICKING = "picking"
    PACKING = "packing"
    PUTAWAY = "putaway"
    STACKING = "stacking"
    STOCK_MOVE = "stock_move"


class TaskStatus(StrEnum):
    PENDING = "pending"
    ASSIGNED = "assigned"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    CANCELLED = "cancelled"


class MovementType(StrEnum):
    """Reason for a stock ledger entry."""

    RECEIPT = "receipt"
    PICK = "pick"
    ADJUSTMENT = "adjustment"
    TRANSFER = "transfer"
    RETURN = "return"
