import re

from app.modules.order.constants import OrderStatus
from app.modules.order.events import (
    OrderApproved,
    OrderCancelled,
    OrderRejected,
    OrderStatusChanged,
    OrderSubmitted,
)
from app.modules.order.models import OrderStatusHistory
from app.shared.events import event_bus
from tests.conftest import auth_headers, make_user_and_token


def _order_payload(seeded_db, quantity=5):
    return {
        "dealer_id": seeded_db["dealer"].dealer_id,
        "warehouse_id": seeded_db["warehouse"].warehouse_id,
        "items": [{"sku_id": seeded_db["sku"].sku_id, "quantity_requested": quantity}],
    }


def test_create_order_success(client, manager_token, seeded_db):
    resp = client.post(
        "/api/v1/orders", json=_order_payload(seeded_db), headers=auth_headers(manager_token)
    )
    assert resp.status_code == 201, resp.text
    body = resp.json()
    assert body["status"] == OrderStatus.SUBMITTED.value
    assert re.match(r"^ORD-\d{6}$", body["order_number"])
    assert body["items"][0]["sku_code"] == seeded_db["sku"].sku_code
    assert body["items"][0]["product_name"] == seeded_db["sku"].name
    assert body["items"][0]["uom"] == seeded_db["sku"].uom


def test_create_order_unknown_dealer_returns_400(client, manager_token, seeded_db):
    payload = _order_payload(seeded_db)
    payload["dealer_id"] = 999999
    resp = client.post("/api/v1/orders", json=payload, headers=auth_headers(manager_token))
    assert resp.status_code == 400


def test_create_order_unknown_sku_returns_400(client, manager_token, seeded_db):
    payload = _order_payload(seeded_db)
    payload["items"][0]["sku_id"] = 999999
    resp = client.post("/api/v1/orders", json=payload, headers=auth_headers(manager_token))
    assert resp.status_code == 400


def test_create_order_duplicate_sku_in_items_returns_422(client, manager_token, seeded_db):
    payload = _order_payload(seeded_db)
    payload["items"] = [payload["items"][0], dict(payload["items"][0])]
    resp = client.post("/api/v1/orders", json=payload, headers=auth_headers(manager_token))
    assert resp.status_code == 422


def test_create_order_requires_order_write_permission(client, viewer_token, seeded_db):
    resp = client.post(
        "/api/v1/orders", json=_order_payload(seeded_db), headers=auth_headers(viewer_token)
    )
    assert resp.status_code == 403


def test_create_order_requires_authentication(client, seeded_db):
    resp = client.post("/api/v1/orders", json=_order_payload(seeded_db))
    assert resp.status_code == 401


def test_approve_order_success(client, db_session, manager_token, seeded_db):
    create_resp = client.post(
        "/api/v1/orders", json=_order_payload(seeded_db), headers=auth_headers(manager_token)
    )
    order_id = create_resp.json()["order_id"]

    resp = client.post(f"/api/v1/orders/{order_id}/approve", headers=auth_headers(manager_token))
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["status"] == OrderStatus.APPROVED.value
    assert body["approved_by"] is not None
    assert body["approved_at"] is not None

    history = (
        db_session.query(OrderStatusHistory)
        .filter_by(order_id=order_id, to_status=OrderStatus.APPROVED.value)
        .all()
    )
    assert len(history) == 1


def test_approve_order_wrong_status_returns_409(client, manager_token, seeded_db):
    create_resp = client.post(
        "/api/v1/orders", json=_order_payload(seeded_db), headers=auth_headers(manager_token)
    )
    order_id = create_resp.json()["order_id"]
    client.post(f"/api/v1/orders/{order_id}/approve", headers=auth_headers(manager_token))

    resp = client.post(f"/api/v1/orders/{order_id}/approve", headers=auth_headers(manager_token))
    assert resp.status_code == 409


def test_approve_order_not_found_returns_404(client, manager_token, seeded_db):
    resp = client.post("/api/v1/orders/999999/approve", headers=auth_headers(manager_token))
    assert resp.status_code == 404


def test_reject_order_success(client, manager_token, seeded_db):
    create_resp = client.post(
        "/api/v1/orders", json=_order_payload(seeded_db), headers=auth_headers(manager_token)
    )
    order_id = create_resp.json()["order_id"]

    resp = client.post(
        f"/api/v1/orders/{order_id}/reject",
        json={"reason": "out of stock"},
        headers=auth_headers(manager_token),
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["status"] == OrderStatus.REJECTED.value
    assert body["rejection_reason"] == "out of stock"


def test_reject_order_requires_reason(client, manager_token, seeded_db):
    create_resp = client.post(
        "/api/v1/orders", json=_order_payload(seeded_db), headers=auth_headers(manager_token)
    )
    order_id = create_resp.json()["order_id"]

    resp = client.post(
        f"/api/v1/orders/{order_id}/reject", json={}, headers=auth_headers(manager_token)
    )
    assert resp.status_code == 422


def test_cancel_order_from_submitted_success(client, manager_token, seeded_db):
    create_resp = client.post(
        "/api/v1/orders", json=_order_payload(seeded_db), headers=auth_headers(manager_token)
    )
    order_id = create_resp.json()["order_id"]

    resp = client.post(
        f"/api/v1/orders/{order_id}/cancel", json={}, headers=auth_headers(manager_token)
    )
    assert resp.status_code == 200
    assert resp.json()["status"] == OrderStatus.CANCELLED.value


def test_cancel_order_from_approved_success(client, manager_token, seeded_db):
    create_resp = client.post(
        "/api/v1/orders", json=_order_payload(seeded_db), headers=auth_headers(manager_token)
    )
    order_id = create_resp.json()["order_id"]
    client.post(f"/api/v1/orders/{order_id}/approve", headers=auth_headers(manager_token))

    resp = client.post(
        f"/api/v1/orders/{order_id}/cancel", json={}, headers=auth_headers(manager_token)
    )
    assert resp.status_code == 200
    assert resp.json()["status"] == OrderStatus.CANCELLED.value


def test_cancel_order_from_rejected_returns_409(client, manager_token, seeded_db):
    create_resp = client.post(
        "/api/v1/orders", json=_order_payload(seeded_db), headers=auth_headers(manager_token)
    )
    order_id = create_resp.json()["order_id"]
    client.post(
        f"/api/v1/orders/{order_id}/reject",
        json={"reason": "no stock"},
        headers=auth_headers(manager_token),
    )

    resp = client.post(
        f"/api/v1/orders/{order_id}/cancel", json={}, headers=auth_headers(manager_token)
    )
    assert resp.status_code == 409


def test_cancel_order_from_fulfilled_returns_409(client, db_session, manager_token, seeded_db):
    from app.modules.order.models import Order

    create_resp = client.post(
        "/api/v1/orders", json=_order_payload(seeded_db), headers=auth_headers(manager_token)
    )
    order_id = create_resp.json()["order_id"]
    # No endpoint reaches "fulfilled" in this slice (depends on the unbuilt
    # inventory picklist sync) — set it directly to exercise the guard.
    order = db_session.get(Order, order_id)
    order.status = OrderStatus.FULFILLED.value
    db_session.commit()

    resp = client.post(
        f"/api/v1/orders/{order_id}/cancel", json={}, headers=auth_headers(manager_token)
    )
    assert resp.status_code == 409


def test_list_orders_filters_by_status(client, manager_token, seeded_db):
    create_resp = client.post(
        "/api/v1/orders", json=_order_payload(seeded_db), headers=auth_headers(manager_token)
    )
    order_id = create_resp.json()["order_id"]
    client.post(f"/api/v1/orders/{order_id}/approve", headers=auth_headers(manager_token))
    client.post(
        "/api/v1/orders", json=_order_payload(seeded_db), headers=auth_headers(manager_token)
    )

    resp = client.get(
        "/api/v1/orders/list", params={"status": "approved"}, headers=auth_headers(manager_token)
    )
    assert resp.status_code == 200
    results = resp.json()
    assert len(results) == 1
    assert results[0]["order_id"] == order_id


def test_list_orders_scoped_to_user_warehouse_access(client, db_session, manager_token, seeded_db):
    client.post(
        "/api/v1/orders", json=_order_payload(seeded_db), headers=auth_headers(manager_token)
    )

    other_warehouse_id = seeded_db["warehouse"].warehouse_id + 1
    restricted_token = make_user_and_token(
        db_session, "dispatcher_no_access", "dispatcher", warehouse_ids=[other_warehouse_id]
    )
    resp = client.get("/api/v1/orders/list", headers=auth_headers(restricted_token))
    assert resp.status_code == 200
    assert resp.json() == []

    full_access_resp = client.get("/api/v1/orders/list", headers=auth_headers(manager_token))
    assert len(full_access_resp.json()) == 1


def test_get_order_returns_items(client, manager_token, seeded_db):
    create_resp = client.post(
        "/api/v1/orders", json=_order_payload(seeded_db), headers=auth_headers(manager_token)
    )
    order_id = create_resp.json()["order_id"]

    resp = client.get(f"/api/v1/orders/{order_id}", headers=auth_headers(manager_token))
    assert resp.status_code == 200
    assert len(resp.json()["items"]) == 1


def test_get_order_not_found_returns_404(client, manager_token, seeded_db):
    resp = client.get("/api/v1/orders/999999", headers=auth_headers(manager_token))
    assert resp.status_code == 404


def test_order_events_published_on_each_transition(db_session, seeded_db):
    from app.modules.order import service

    seen = []
    for event_type in (
        OrderSubmitted,
        OrderApproved,
        OrderRejected,
        OrderCancelled,
        OrderStatusChanged,
    ):
        event_bus.subscribe(event_type, lambda e: seen.append(e))

    order = service.create_order(
        db_session,
        dealer_id=seeded_db["dealer"].dealer_id,
        created_by=1,
        warehouse_id=seeded_db["warehouse"].warehouse_id,
        expected_delivery_date=None,
        notes=None,
        items=[{"sku_id": seeded_db["sku"].sku_id, "quantity_requested": 1}],
    )
    service.approve_order(db_session, order.order_id, approved_by=1)

    types_seen = [type(e) for e in seen]
    assert OrderSubmitted in types_seen
    assert OrderApproved in types_seen
    assert OrderStatusChanged in types_seen
