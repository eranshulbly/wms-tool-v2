"""user_auth module.

Responsibility:
    - Users (accounts, credentials, profiles)
    - Dealers (customer/dealer master data)
    - Roles & permissions
    - Authentication & authorization (login, tokens, password handling)

Owned tables: users, dealers, roles, role_permissions, user_warehouse_access, ...

Future service boundary: "Identity & Partner Service". Other modules reference
users/dealers by ID only — never via cross-module foreign keys.
"""
