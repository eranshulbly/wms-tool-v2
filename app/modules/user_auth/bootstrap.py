"""Idempotent seeding of the built-in RBAC catalog (permissions + system roles).

Run once after migrations (e.g. a CLI command or app startup). Safe to re-run:
it only inserts what's missing, and never overwrites admin customisations.
"""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.user_auth.constants import DEFAULT_ROLE_PERMISSIONS, PermissionCode
from app.modules.user_auth.models import Permission, Role, RolePermission


def seed_rbac(db: Session) -> None:
    # 1. Permissions
    existing = {p.code: p for p in db.scalars(select(Permission)).all()}
    by_code: dict[str, Permission] = dict(existing)
    for code in PermissionCode:
        if code.value not in by_code:
            perm = Permission(code=code.value, description=f"Allows {code.value}")
            db.add(perm)
            db.flush()
            by_code[code.value] = perm

    # 2. System roles + their permissions
    existing_roles = {r.name: r for r in db.scalars(select(Role)).all()}
    for role_name, perm_codes in DEFAULT_ROLE_PERMISSIONS.items():
        role = existing_roles.get(role_name)
        if role is None:
            role = Role(name=role_name, description=f"Built-in {role_name} role", is_system=True)
            db.add(role)
            db.flush()

        linked = {
            rp.permission_id
            for rp in db.scalars(
                select(RolePermission).where(RolePermission.role_id == role.role_id)
            ).all()
        }
        for code in perm_codes:
            pid = by_code[code.value].permission_id
            if pid not in linked:
                db.add(RolePermission(role_id=role.role_id, permission_id=pid))

    db.commit()
