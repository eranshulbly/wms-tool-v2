"""Domain events published by the order module.

These form the stable contract other modules subscribe to. When the order module
becomes its own service, these become messages on the broker (SNS/SQS).
"""

from dataclasses import dataclass

from app.shared.events import Event


@dataclass
class OrderCreated(Event):
    order_id: int
    dealer_id: int


@dataclass
class OrderStatusChanged(Event):
    order_id: int
    old_status: str
    new_status: str
