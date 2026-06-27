"""order module.

Responsibility:
    - Order creation and line items
    - Order lifecycle / status management
    - Linking orders to dealers (by dealer_id) and SKUs (by sku_id)

Owned tables: orders, order_lines, order_status_history, ...

Publishes domain events (OrderCreated, OrderStatusChanged) on the event bus so
downstream modules (e.g. assignment) can react without this module knowing them.

Future service boundary: "Order Service".
"""
