"""Domain events published by the inventory module.

These are the triggers the assignment module turns into jobs:
    TransferInCompleted → stacking job
    PicklistGenerated   → picking job
    PickingCompleted    → packing job
"""

from dataclasses import dataclass

from app.shared.events import Event


@dataclass
class TransferInCompleted(Event):
    transfer_id: int
    warehouse_id: int


@dataclass
class PicklistGenerated(Event):
    picklist_id: int
    order_id: int
    warehouse_id: int


@dataclass
class PickingCompleted(Event):
    picklist_id: int
    order_id: int
    warehouse_id: int
