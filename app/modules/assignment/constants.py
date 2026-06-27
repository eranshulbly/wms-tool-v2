"""Assignment domain constants.

The `jobs` table is the warehouse's single work queue. Each job has a job_type
and is created reactively from events emitted by other modules.
"""

from enum import StrEnum


class JobType(StrEnum):
    STACKING = "stacking"      # put received stock onto racks (after transfer-in)
    PICKING = "picking"        # pick items for a picklist
    PACKING = "packing"        # pack a picked order
    PUTAWAY = "putaway"        # put away stock to a location
    STOCK_MOVE = "stock_move"  # internal stock movement


class JobStatus(StrEnum):
    PENDING = "pending"          # created, not yet assigned (sits in queue)
    ASSIGNED = "assigned"        # assigned to a worker, not started
    IN_PROGRESS = "in_progress"  # worker is doing it
    COMPLETED = "completed"
    CANCELLED = "cancelled"


class JobSource(StrEnum):
    """What a job references via source_id (a soft, no-FK pointer)."""

    PICKLIST = "picklist"      # → inventory.picklists.picklist_id
    TRANSFER = "transfer"      # → inventory transfer / receipt
    ORDER = "order"            # → order.orders.order_id
    STOCK_MOVE = "stock_move"  # → inventory stock-move request
    MANUAL = "manual"          # created by a supervisor, no source row


class AvailabilityStatus(StrEnum):
    AVAILABLE = "available"
    BUSY = "busy"
    OFFLINE = "offline"


# Eligibility: which RBAC permission a worker needs to be assigned a job_type.
# Plain permission-code strings (not imported from user_auth) to keep modules
# decoupled — the eligibility check calls user_auth.service with these codes.
JOB_TYPE_PERMISSION: dict[JobType, str] = {
    JobType.STACKING: "inventory:stack",
    JobType.PICKING: "inventory:pick",
    JobType.PACKING: "inventory:pack",
    JobType.PUTAWAY: "inventory:putaway",
    JobType.STOCK_MOVE: "inventory:move",
}
