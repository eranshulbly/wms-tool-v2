"""Public business logic for the order module.

Creating an order or changing its status should publish the corresponding domain
event via app.shared.events.event_bus, e.g.:

    from app.shared.events import event_bus
    from app.modules.order.events import OrderStatusChanged
    event_bus.publish(OrderStatusChanged(order_id, old, new))

so downstream modules (assignment) react without being called directly.
"""

# Define service functions/classes here as features are built, e.g.:
#
# def create_order(db, payload) -> ...: ...
# def change_status(db, order_id: int, new_status: OrderStatus) -> ...: ...
