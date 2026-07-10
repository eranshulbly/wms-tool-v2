"""Inventory domain constants.

Note: assignable work (picking/packing/stacking/...) is modelled as `jobs` in the
ASSIGNMENT module, not here. Inventory owns stock, the ledger, locations, and
(to be built) picklists. Picklist statuses will be added with the picklist tables.
"""

from enum import StrEnum


class MovementType(StrEnum):
    """Reason for a stock ledger entry."""

    RECEIPT = "receipt"
    PICK = "pick"
    ADJUSTMENT = "adjustment"
    TRANSFER = "transfer"
    RETURN = "return"


class PicklistStatus(StrEnum):
    """Lifecycle of a picklist generated when an order is approved."""

    PENDING = "pending"          # generated, not yet picked
    IN_PROGRESS = "in_progress"  # partially picked
    COMPLETED = "completed"      # picking confirmed (stock drawn down)
    CANCELLED = "cancelled"


class PicklistItemStatus(StrEnum):
    PENDING = "pending"    # nothing picked yet
    PICKED = "picked"      # picked in full
    SHORT = "short"        # picked less than required (stock ran out)
