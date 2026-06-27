"""order module.

Responsibility:
    - Order creation and line items
    - Order lifecycle / status management
    - Linking orders to dealers (by dealer_id) and SKUs (by sku_id)

Owned tables: orders, order_items, order_status_history

An order is the dealer's DEMAND (placed by a sales rep, created already
'submitted'). A manager approves it whole-order; only then does the inventory
module generate a picklist (which lives in inventory and may differ from the
order). Publishes OrderSubmitted, OrderApproved, OrderRejected, OrderCancelled,
OrderStatusChanged on the event bus so downstream modules (inventory, assignment)
can react without this module knowing them.

Future service boundary: "Order Service".
"""
