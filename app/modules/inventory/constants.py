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
