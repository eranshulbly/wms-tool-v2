"""inventory module.

Responsibility:
    - Warehouse operations: picking, packing, stacking/put-away
    - Stock movement and current stock levels (by SKU + location)
    - Locations / bins, and the warehouse task records that workers execute

Owned tables: stock, inventory_transactions (ledger), locations, warehouse_tasks, ...

Inventory correctness is enforced at the SQL level (atomic conditional updates,
SELECT ... FOR UPDATE, append-only ledger) — see README.

Future service boundary: "Inventory & Fulfillment Service".
"""
