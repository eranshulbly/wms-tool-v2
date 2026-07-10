"""Shared pytest fixtures: an isolated in-memory SQLite DB per test, with
get_db overridden on the FastAPI app, plus helpers for authenticated requests.

Note: the `client` fixture deliberately does NOT use `with TestClient(app) as c:`
(which would trigger FastAPI's startup event and attempt to seed against the
real configured database_url). Plain `TestClient(app)` still serves requests
and respects dependency_overrides; it just skips the lifespan/startup event —
exactly what we want since tests build their own seed data via `seeded_db`.
"""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import BigInteger, create_engine, event
from sqlalchemy.ext.compiler import compiles
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import app.models  # noqa: F401 - register all module models on Base.metadata
from app.core.database import Base, get_db
from app.main import app
from app.modules.catalog.models import Sku
from app.modules.inventory.models import Warehouse
from app.modules.user_auth import service as user_auth_service
from app.modules.user_auth.bootstrap import seed_rbac
from app.modules.user_auth.models import Dealer


@compiles(BigInteger, "sqlite")
def _compile_big_integer_as_integer_on_sqlite(type_, compiler, **kw):
    # SQLite only aliases a primary-key column to its autoincrementing rowid
    # when the column is declared as exactly INTEGER — BigInteger compiles to
    # BIGINT, which silently drops autoincrement and leaves PK columns NULL on
    # insert. Postgres is unaffected (this only patches the sqlite dialect).
    return "INTEGER"


@pytest.fixture()
def engine():
    eng = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,  # single shared in-memory DB across connections in this test
    )

    @event.listens_for(eng, "connect")
    def _enable_fk(dbapi_conn, _):
        dbapi_conn.execute("PRAGMA foreign_keys=ON")

    Base.metadata.create_all(eng)
    yield eng
    Base.metadata.drop_all(eng)


@pytest.fixture()
def db_session(engine):
    TestingSessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False)
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture()
def client(engine):
    TestingSessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False)

    def _override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = _override_get_db
    c = TestClient(app)
    yield c
    app.dependency_overrides.clear()


@pytest.fixture()
def seeded_db(db_session):
    """RBAC seed + one warehouse + one dealer + one SKU — the minimum fixture
    data most order tests need."""
    seed_rbac(db_session)
    warehouse = Warehouse(code="WH1", name="Main Warehouse")
    dealer = Dealer(dealer_code="D001", name="Acme Hardware", status="active")
    sku = Sku(sku_code="SKU-1", name="Hinge 4-inch", uom="pcs", is_active=True)
    db_session.add_all([warehouse, dealer, sku])
    db_session.commit()
    db_session.refresh(warehouse)
    db_session.refresh(dealer)
    db_session.refresh(sku)
    return {"warehouse": warehouse, "dealer": dealer, "sku": sku}


def make_user_and_token(
    db_session, username: str, role_name: str, warehouse_ids: list[int] | None = None
) -> str:
    user = user_auth_service.create_user(
        db_session,
        username=username,
        email=f"{username}@example.com",
        password="password123",
        full_name=username,
        phone=None,
        role_names=[role_name],
        warehouse_ids=warehouse_ids or [],
    )
    access, _ = user_auth_service.issue_tokens(db_session, user)
    return access


@pytest.fixture()
def admin_token(db_session, seeded_db) -> str:
    return make_user_and_token(db_session, "admin1", "admin")


@pytest.fixture()
def manager_token(db_session, seeded_db) -> str:
    return make_user_and_token(db_session, "manager1", "manager")


@pytest.fixture()
def viewer_token(db_session, seeded_db) -> str:
    return make_user_and_token(db_session, "viewer1", "viewer")


def auth_headers(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}
