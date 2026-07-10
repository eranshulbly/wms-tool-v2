from tests.conftest import auth_headers

SKU_PAYLOAD = {
    "sku_code": "EBCO-TEST-1",
    "name": "Test Hinge",
    "uom": "pcs",
    "price": 99.5,
}


def test_create_sku_requires_catalog_manage(client, viewer_token, seeded_db):
    resp = client.post(
        "/api/v1/catalog/skus", json=SKU_PAYLOAD, headers=auth_headers(viewer_token)
    )
    assert resp.status_code == 403


def test_create_sku_success(client, manager_token, seeded_db):
    resp = client.post(
        "/api/v1/catalog/skus", json=SKU_PAYLOAD, headers=auth_headers(manager_token)
    )
    assert resp.status_code == 201, resp.text
    body = resp.json()
    assert body["sku_code"] == "EBCO-TEST-1"
    assert body["is_active"] is True


def test_duplicate_sku_code_returns_409(client, manager_token, seeded_db):
    client.post("/api/v1/catalog/skus", json=SKU_PAYLOAD, headers=auth_headers(manager_token))
    resp = client.post(
        "/api/v1/catalog/skus", json=SKU_PAYLOAD, headers=auth_headers(manager_token)
    )
    assert resp.status_code == 409


def test_create_sku_unknown_category_returns_400(client, manager_token, seeded_db):
    payload = {**SKU_PAYLOAD, "category_id": 999999}
    resp = client.post("/api/v1/catalog/skus", json=payload, headers=auth_headers(manager_token))
    assert resp.status_code == 400


def test_list_skus_requires_auth(client, seeded_db):
    resp = client.get("/api/v1/catalog/skus")
    assert resp.status_code == 401


def test_list_skus_success(client, manager_token, seeded_db):
    client.post("/api/v1/catalog/skus", json=SKU_PAYLOAD, headers=auth_headers(manager_token))
    resp = client.get("/api/v1/catalog/skus", headers=auth_headers(manager_token))
    assert resp.status_code == 200
    codes = [s["sku_code"] for s in resp.json()]
    # seeded_db already inserts SKU-1; plus the one we just created
    assert "EBCO-TEST-1" in codes
    assert "SKU-1" in codes


def test_get_sku_not_found_returns_404(client, manager_token, seeded_db):
    resp = client.get("/api/v1/catalog/skus/999999", headers=auth_headers(manager_token))
    assert resp.status_code == 404


def test_update_sku_changes_fields(client, manager_token, seeded_db):
    created = client.post(
        "/api/v1/catalog/skus", json=SKU_PAYLOAD, headers=auth_headers(manager_token)
    ).json()
    sku_id = created["sku_id"]

    resp = client.patch(
        f"/api/v1/catalog/skus/{sku_id}",
        json={"price": 120.0, "is_active": False},
        headers=auth_headers(manager_token),
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["price"] == 120.0
    assert body["is_active"] is False
    assert body["name"] == "Test Hinge"  # unchanged


def test_update_sku_requires_catalog_manage(client, viewer_token, manager_token, seeded_db):
    created = client.post(
        "/api/v1/catalog/skus", json=SKU_PAYLOAD, headers=auth_headers(manager_token)
    ).json()
    resp = client.patch(
        f"/api/v1/catalog/skus/{created['sku_id']}",
        json={"price": 1.0},
        headers=auth_headers(viewer_token),
    )
    assert resp.status_code == 403


def test_create_and_list_category(client, manager_token, seeded_db):
    create = client.post(
        "/api/v1/catalog/categories",
        json={"name": "Drawer Systems"},
        headers=auth_headers(manager_token),
    )
    assert create.status_code == 201, create.text

    listing = client.get("/api/v1/catalog/categories", headers=auth_headers(manager_token))
    assert listing.status_code == 200
    assert "Drawer Systems" in [c["name"] for c in listing.json()]
