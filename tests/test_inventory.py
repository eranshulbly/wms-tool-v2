from tests.conftest import auth_headers


def test_create_warehouse_requires_warehouse_all_permission(client, viewer_token, seeded_db):
    resp = client.post(
        "/api/v1/inventory/warehouses",
        json={"code": "WH2", "name": "Second Warehouse"},
        headers=auth_headers(viewer_token),
    )
    assert resp.status_code == 403


def test_create_warehouse_succeeds_with_warehouse_all_permission(
    client, manager_token, seeded_db
):
    resp = client.post(
        "/api/v1/inventory/warehouses",
        json={"code": "WH2", "name": "Second Warehouse"},
        headers=auth_headers(manager_token),
    )
    assert resp.status_code == 201, resp.text
    assert resp.json()["code"] == "WH2"


def test_duplicate_warehouse_code_returns_409(client, manager_token, seeded_db):
    resp = client.post(
        "/api/v1/inventory/warehouses",
        json={"code": "WH1", "name": "Duplicate"},
        headers=auth_headers(manager_token),
    )
    assert resp.status_code == 409


def test_list_warehouses_requires_inventory_read(client, seeded_db):
    resp = client.get("/api/v1/inventory/warehouses")
    assert resp.status_code == 401


def test_list_warehouses_success(client, viewer_token, seeded_db):
    resp = client.get("/api/v1/inventory/warehouses", headers=auth_headers(viewer_token))
    assert resp.status_code == 200
    codes = [w["code"] for w in resp.json()]
    assert "WH1" in codes
