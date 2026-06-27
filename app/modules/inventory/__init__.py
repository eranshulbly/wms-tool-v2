"""inventory module.

Responsibility:
    - Warehouse operations: picking, packing, stacking/put-away
    - Stock movement and current stock levels (by SKU + location)
    - Locations / bins, and the warehouse task records that workers execute

Owned tables: stock, inventory_transactions (ledger), locations, picklists,
              picklist_items  (picklists to be built with this module)

Note: assignable work (picking/packing/stacking) is modelled as `jobs` in the
ASSIGNMENT module, not here. Inventory emits domain events (TransferInCompleted,
PicklistGenerated, PickingCompleted) that assignment turns into jobs.

Inventory correctness is enforced at the SQL level (atomic conditional updates,
SELECT ... FOR UPDATE, append-only ledger) — see README.

Future service boundary: "Inventory & Fulfillment Service".
"""
