"""catalog module.

Responsibility:
    - SKUs / products and their attributes (name, description, size, weight)
    - Product images / media references
    - Categories, units of measure, barcodes
    - Pricing/master attributes (non-stock; stock lives in `inventory`)

Owned tables: skus, sku_images, categories, ...

Future service boundary: "Catalog Service". Quantities on hand are NOT here —
they belong to the inventory module.
"""
