from tests.conftest import auth_headers


def _ids(seeded_db):
    return seeded_db["warehouse"].warehouse_id, seeded_db["sku"].sku_id


def test_receive_stock_success(client, manager_token, seeded_db):
    wh, sku = _ids(seeded_db)
    resp = client.post(
        "/api/v1/inventory/stock/receive",
        json={"warehouse_id": wh, "sku_id": sku, "quantity": 100},
        headers=auth_headers(manager_token),
    )
    assert resp.status_code == 201, resp.text
    body = resp.json()
    assert body["movement_type"] == "receipt"
    assert body["quantity_delta"] == 100
    assert body["quantity_after"] == 100


def test_receive_accumulates_on_hand(client, manager_token, seeded_db):
    wh, sku = _ids(seeded_db)
    hdr = auth_headers(manager_token)
    client.post(
        "/api/v1/inventory/stock/receive",
        json={"warehouse_id": wh, "sku_id": sku, "quantity": 100},
        headers=hdr,
    )
    client.post(
        "/api/v1/inventory/stock/receive",
        json={"warehouse_id": wh, "sku_id": sku, "quantity": 50},
        headers=hdr,
    )
    stock = client.get(f"/api/v1/inventory/stock/{wh}/{sku}", headers=hdr).json()
    assert stock["quantity"] == 150


def test_receive_requires_inventory_move_permission(client, viewer_token, seeded_db):
    wh, sku = _ids(seeded_db)
    resp = client.post(
        "/api/v1/inventory/stock/receive",
        json={"warehouse_id": wh, "sku_id": sku, "quantity": 10},
        headers=auth_headers(viewer_token),
    )
    assert resp.status_code == 403


def test_receive_zero_quantity_rejected(client, manager_token, seeded_db):
    wh, sku = _ids(seeded_db)
    resp = client.post(
        "/api/v1/inventory/stock/receive",
        json={"warehouse_id": wh, "sku_id": sku, "quantity": 0},
        headers=auth_headers(manager_token),
    )
    assert resp.status_code == 422  # Pydantic gt=0


def test_receive_unknown_sku_returns_400(client, manager_token, seeded_db):
    wh, _ = _ids(seeded_db)
    resp = client.post(
        "/api/v1/inventory/stock/receive",
        json={"warehouse_id": wh, "sku_id": 999999, "quantity": 10},
        headers=auth_headers(manager_token),
    )
    assert resp.status_code == 400


def test_adjust_up_and_down(client, manager_token, seeded_db):
    wh, sku = _ids(seeded_db)
    hdr = auth_headers(manager_token)
    client.post(
        "/api/v1/inventory/stock/receive",
        json={"warehouse_id": wh, "sku_id": sku, "quantity": 20},
        headers=hdr,
    )
    down = client.post(
        "/api/v1/inventory/stock/adjust",
        json={"warehouse_id": wh, "sku_id": sku, "delta": -5, "notes": "damaged"},
        headers=hdr,
    )
    assert down.status_code == 201, down.text
    assert down.json()["quantity_after"] == 15
    assert down.json()["movement_type"] == "adjustment"


def test_adjust_below_zero_returns_409(client, manager_token, seeded_db):
    wh, sku = _ids(seeded_db)
    hdr = auth_headers(manager_token)
    client.post(
        "/api/v1/inventory/stock/receive",
        json={"warehouse_id": wh, "sku_id": sku, "quantity": 3},
        headers=hdr,
    )
    resp = client.post(
        "/api/v1/inventory/stock/adjust",
        json={"warehouse_id": wh, "sku_id": sku, "delta": -10},
        headers=hdr,
    )
    assert resp.status_code == 409


def test_idempotent_receive_is_noop(client, manager_token, seeded_db):
    wh, sku = _ids(seeded_db)
    hdr = auth_headers(manager_token)
    body = {
        "warehouse_id": wh,
        "sku_id": sku,
        "quantity": 40,
        "idempotency_key": "delivery-2026-07-10-ebco-001",
    }
    first = client.post("/api/v1/inventory/stock/receive", json=body, headers=hdr)
    second = client.post("/api/v1/inventory/stock/receive", json=body, headers=hdr)
    assert first.status_code == 201
    assert second.status_code == 201
    # Same transaction returned, stock only incremented once.
    assert first.json()["transaction_id"] == second.json()["transaction_id"]
    stock = client.get(f"/api/v1/inventory/stock/{wh}/{sku}", headers=hdr).json()
    assert stock["quantity"] == 40


def test_list_stock_and_transactions(client, manager_token, seeded_db):
    wh, sku = _ids(seeded_db)
    hdr = auth_headers(manager_token)
    client.post(
        "/api/v1/inventory/stock/receive",
        json={"warehouse_id": wh, "sku_id": sku, "quantity": 12},
        headers=hdr,
    )
    stock_list = client.get("/api/v1/inventory/stock", headers=hdr).json()
    assert any(s["sku_id"] == sku and s["quantity"] == 12 for s in stock_list)

    txns = client.get(
        f"/api/v1/inventory/transactions?warehouse_id={wh}&sku_id={sku}", headers=hdr
    ).json()
    assert len(txns) >= 1
    assert txns[0]["quantity_after"] == 12


def test_get_stock_not_found_returns_404(client, manager_token, seeded_db):
    wh, _ = _ids(seeded_db)
    resp = client.get(f"/api/v1/inventory/stock/{wh}/999999", headers=auth_headers(manager_token))
    assert resp.status_code == 404
