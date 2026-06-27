"""Domain events published by the order module.

These form the stable contract other modules subscribe to. When the order module
becomes its own service, these become messages on the broker (SNS/SQS).

Key flow: OrderApproved is the trigger for the inventory module to generate a
picklist and the assignment module to assign a free picker.
"""

from dataclasses import dataclass

from app.shared.events import Event


@dataclass
class OrderSubmitted(Event):
    order_id: int
    dealer_id: int


@dataclass
class OrderApproved(Event):
    order_id: int
    approved_by: int


@dataclass
class OrderRejected(Event):
    order_id: int
    approved_by: int
    reason: str | None = None


@dataclass
class OrderCancelled(Event):
    order_id: int


@dataclass
class OrderStatusChanged(Event):
    order_id: int
    old_status: str
    new_status: str
