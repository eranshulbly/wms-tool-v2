"""End-to-end order fulfilment: approve -> picklist -> pick -> stock drawn down."""

from tests.conftest import auth_headers


def _setup(client, hdr, seeded_db, on_hand, order_qty):
    """Receive `on_hand` units, place an order for `order_qty`, return (order_id, wh, sku)."""
    wh = seeded_db["warehouse"].warehouse_id
    sku = seeded_db["sku"].sku_id
    if on_hand:
        client.post(
            "/api/v1/inventory/stock/receive",
            json={"warehouse_id": wh, "sku_id": sku, "quantity": on_hand},
            headers=hdr,
        )
    order = client.post(
        "/api/v1/orders",
        json={"dealer_id": seeded_db["dealer"].dealer_id, "warehouse_id": wh,
              "items": [{"sku_id": sku, "quantity_requested": order_qty}]},
        headers=hdr,
    ).json()
    return order["order_id"], wh, sku


def test_approve_generates_picklist(client, admin_token, seeded_db):
    hdr = auth_headers(admin_token)
    order_id, wh, sku = _setup(client, hdr, seeded_db, on_hand=100, order_qty=30)
    client.post(f"/api/v1/orders/{order_id}/approve", headers=hdr)

    pls = client.get(f"/api/v1/inventory/picklists?order_id={order_id}", headers=hdr).json()
    assert len(pls) == 1
    pl = pls[0]
    assert pl["status"] == "pending"
    assert pl["items"][0]["sku_id"] == sku
    assert pl["items"][0]["quantity_to_pick"] == 30


def test_full_pick_fulfills_order_and_draws_down_stock(client, admin_token, seeded_db):
    hdr = auth_headers(admin_token)
    order_id, wh, sku = _setup(client, hdr, seeded_db, on_hand=100, order_qty=30)
    client.post(f"/api/v1/orders/{order_id}/approve", headers=hdr)
    pl = client.get(f"/api/v1/inventory/picklists?order_id={order_id}", headers=hdr).json()[0]

    # Confirm pick with no explicit picks => picks full quantity_to_pick.
    resp = client.post(f"/api/v1/inventory/picklists/{pl['picklist_id']}/complete",
                       json={"picks": []}, headers=hdr)
    assert resp.status_code == 200, resp.text
    assert resp.json()["status"] == "completed"

    # Order is now fulfilled...
    order = client.get(f"/api/v1/orders/{order_id}", headers=hdr).json()
    assert order["status"] == "fulfilled"
    assert order["items"][0]["quantity_fulfilled"] == 30
    # ...and stock dropped 100 -> 70.
    stock = client.get(f"/api/v1/inventory/stock/{wh}/{sku}", headers=hdr).json()
    assert stock["quantity"] == 70


def test_short_pick_partially_fulfills(client, admin_token, seeded_db):
    hdr = auth_headers(admin_token)
    order_id, wh, sku = _setup(client, hdr, seeded_db, on_hand=100, order_qty=50)
    client.post(f"/api/v1/orders/{order_id}/approve", headers=hdr)
    pl = client.get(f"/api/v1/inventory/picklists?order_id={order_id}", headers=hdr).json()[0]
    item_id = pl["items"][0]["picklist_item_id"]

    # Only 20 of the 50 picked.
    resp = client.post(f"/api/v1/inventory/picklists/{pl['picklist_id']}/complete",
                       json={"picks": [{"picklist_item_id": item_id, "quantity_picked": 20}]},
                       headers=hdr)
    assert resp.status_code == 200, resp.text

    order = client.get(f"/api/v1/orders/{order_id}", headers=hdr).json()
    assert order["status"] == "partially_fulfilled"
    assert order["items"][0]["quantity_fulfilled"] == 20
    stock = client.get(f"/api/v1/inventory/stock/{wh}/{sku}", headers=hdr).json()
    assert stock["quantity"] == 80


def test_pick_more_than_on_hand_returns_409(client, admin_token, seeded_db):
    hdr = auth_headers(admin_token)
    order_id, wh, sku = _setup(client, hdr, seeded_db, on_hand=10, order_qty=50)
    client.post(f"/api/v1/orders/{order_id}/approve", headers=hdr)
    pl = client.get(f"/api/v1/inventory/picklists?order_id={order_id}", headers=hdr).json()[0]
    item_id = pl["items"][0]["picklist_item_id"]

    # Try to pick 50 when only 10 on hand.
    resp = client.post(f"/api/v1/inventory/picklists/{pl['picklist_id']}/complete",
                       json={"picks": [{"picklist_item_id": item_id, "quantity_picked": 50}]},
                       headers=hdr)
    assert resp.status_code == 409
    # Stock untouched (transaction rolled back).
    stock = client.get(f"/api/v1/inventory/stock/{wh}/{sku}", headers=hdr).json()
    assert stock["quantity"] == 10


def test_complete_requires_inventory_pick_permission(client, viewer_token, admin_token, seeded_db):
    hdr = auth_headers(admin_token)
    order_id, wh, sku = _setup(client, hdr, seeded_db, on_hand=100, order_qty=10)
    client.post(f"/api/v1/orders/{order_id}/approve", headers=hdr)
    pl = client.get(f"/api/v1/inventory/picklists?order_id={order_id}", headers=hdr).json()[0]

    # viewer has inventory:read but not inventory:pick
    resp = client.post(f"/api/v1/inventory/picklists/{pl['picklist_id']}/complete",
                       json={"picks": []}, headers=auth_headers(viewer_token))
    assert resp.status_code == 403


def test_double_complete_returns_400(client, admin_token, seeded_db):
    hdr = auth_headers(admin_token)
    order_id, wh, sku = _setup(client, hdr, seeded_db, on_hand=100, order_qty=10)
    client.post(f"/api/v1/orders/{order_id}/approve", headers=hdr)
    pl = client.get(f"/api/v1/inventory/picklists?order_id={order_id}", headers=hdr).json()[0]
    client.post(f"/api/v1/inventory/picklists/{pl['picklist_id']}/complete", json={"picks": []}, headers=hdr)

    resp = client.post(f"/api/v1/inventory/picklists/{pl['picklist_id']}/complete", json={"picks": []}, headers=hdr)
    assert resp.status_code == 400
