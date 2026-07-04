from app.modules.user_auth import service as user_auth_service
from tests.conftest import auth_headers


def _create_login_user(
    db_session, seeded_db, username="alice", role="manager", password="password123"
):
    return user_auth_service.create_user(
        db_session,
        username=username,
        email=f"{username}@example.com",
        password=password,
        full_name=username,
        phone=None,
        role_names=[role],
        warehouse_ids=[],
    )


def test_login_success_returns_tokens(client, db_session, seeded_db):
    _create_login_user(db_session, seeded_db)
    resp = client.post(
        "/api/v1/auth/login", json={"username": "alice", "password": "password123"}
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["access_token"]
    assert body["refresh_token"]
    assert body["token_type"] == "bearer"


def test_login_wrong_password_returns_401(client, db_session, seeded_db):
    _create_login_user(db_session, seeded_db)
    resp = client.post("/api/v1/auth/login", json={"username": "alice", "password": "wrong"})
    assert resp.status_code == 401


def test_login_blocked_user_returns_401(client, db_session, seeded_db):
    user = _create_login_user(db_session, seeded_db, username="bob")
    user.status = "blocked"
    db_session.commit()

    resp = client.post("/api/v1/auth/login", json={"username": "bob", "password": "password123"})
    assert resp.status_code == 401


def test_refresh_rotates_token(client, db_session, seeded_db):
    _create_login_user(db_session, seeded_db, username="carol")
    login_resp = client.post(
        "/api/v1/auth/login", json={"username": "carol", "password": "password123"}
    )
    old_refresh = login_resp.json()["refresh_token"]

    refresh_resp = client.post("/api/v1/auth/refresh", json={"refresh_token": old_refresh})
    assert refresh_resp.status_code == 200
    assert refresh_resp.json()["refresh_token"] != old_refresh

    reuse_resp = client.post("/api/v1/auth/refresh", json={"refresh_token": old_refresh})
    assert reuse_resp.status_code == 401


def test_create_user_requires_user_manage_permission(client, viewer_token, seeded_db):
    resp = client.post(
        "/api/v1/auth/users",
        json={"username": "newuser", "email": "new@example.com", "password": "password123"},
        headers=auth_headers(viewer_token),
    )
    assert resp.status_code == 403


def test_create_user_succeeds_with_user_manage_permission(client, manager_token, seeded_db):
    resp = client.post(
        "/api/v1/auth/users",
        json={"username": "newuser", "email": "new@example.com", "password": "password123"},
        headers=auth_headers(manager_token),
    )
    assert resp.status_code == 201, resp.text
    assert resp.json()["username"] == "newuser"


def test_create_dealer_requires_dealer_manage_permission(client, viewer_token, seeded_db):
    resp = client.post(
        "/api/v1/auth/dealers",
        json={"dealer_code": "D999", "name": "New Dealer"},
        headers=auth_headers(viewer_token),
    )
    assert resp.status_code == 403


def test_me_returns_current_user_permissions(client, manager_token, seeded_db):
    resp = client.get("/api/v1/auth/me", headers=auth_headers(manager_token))
    assert resp.status_code == 200
    body = resp.json()
    assert "order:write" in body["permissions"]
    assert body["has_all_warehouses"] is True
