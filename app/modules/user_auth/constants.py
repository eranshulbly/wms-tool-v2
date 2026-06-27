"""user_auth domain constants: statuses + the RBAC catalog.

PermissionCode and DEFAULT_ROLE_PERMISSIONS are the single source of truth for
the seeded permissions/roles (see bootstrap.seed_rbac).
"""

from enum import StrEnum


class UserStatus(StrEnum):
    PENDING = "pending"
    ACTIVE = "active"
    BLOCKED = "blocked"


class DealerStatus(StrEnum):
    ACTIVE = "active"
    INACTIVE = "inactive"


class PermissionCode(StrEnum):
    """Granular permissions, named `<module>:<action>`.

    A user's effective permissions = the union across all their roles.
    """

    USER_READ = "user:read"
    USER_MANAGE = "user:manage"
    DEALER_READ = "dealer:read"
    DEALER_MANAGE = "dealer:manage"
    CATALOG_READ = "catalog:read"
    CATALOG_MANAGE = "catalog:manage"
    ORDER_READ = "order:read"
    ORDER_WRITE = "order:write"
    INVENTORY_READ = "inventory:read"
    INVENTORY_PICK = "inventory:pick"
    INVENTORY_PACK = "inventory:pack"
    INVENTORY_STACK = "inventory:stack"
    INVENTORY_PUTAWAY = "inventory:putaway"
    INVENTORY_MOVE = "inventory:move"
    ASSIGNMENT_READ = "assignment:read"
    ASSIGNMENT_MANAGE = "assignment:manage"
    REPORT_VIEW = "report:view"
    # Scope override: grants access to ALL warehouses, bypassing user_warehouse_access.
    WAREHOUSE_ALL = "warehouse:all"


# Built-in roles and the permissions they grant. Seeded as is_system roles.
DEFAULT_ROLE_PERMISSIONS: dict[str, list[PermissionCode]] = {
    "admin": list(PermissionCode),
    "manager": [
        PermissionCode.USER_READ,
        PermissionCode.USER_MANAGE,
        PermissionCode.DEALER_READ,
        PermissionCode.DEALER_MANAGE,
        PermissionCode.CATALOG_READ,
        PermissionCode.CATALOG_MANAGE,
        PermissionCode.ORDER_READ,
        PermissionCode.ORDER_WRITE,
        PermissionCode.INVENTORY_READ,
        PermissionCode.INVENTORY_STACK,
        PermissionCode.INVENTORY_MOVE,
        PermissionCode.ASSIGNMENT_READ,
        PermissionCode.ASSIGNMENT_MANAGE,
        PermissionCode.REPORT_VIEW,
        PermissionCode.WAREHOUSE_ALL,
    ],
    "picker": [
        PermissionCode.ORDER_READ,
        PermissionCode.INVENTORY_READ,
        PermissionCode.INVENTORY_PICK,
        PermissionCode.ASSIGNMENT_READ,
    ],
    "packer": [
        PermissionCode.ORDER_READ,
        PermissionCode.INVENTORY_READ,
        PermissionCode.INVENTORY_PACK,
        PermissionCode.ASSIGNMENT_READ,
    ],
    "dispatcher": [
        PermissionCode.ORDER_READ,
        PermissionCode.ORDER_WRITE,
        PermissionCode.INVENTORY_READ,
        PermissionCode.INVENTORY_MOVE,
        PermissionCode.ASSIGNMENT_READ,
    ],
    "viewer": [
        PermissionCode.USER_READ,
        PermissionCode.DEALER_READ,
        PermissionCode.CATALOG_READ,
        PermissionCode.ORDER_READ,
        PermissionCode.INVENTORY_READ,
        PermissionCode.ASSIGNMENT_READ,
        PermissionCode.REPORT_VIEW,
    ],
}
