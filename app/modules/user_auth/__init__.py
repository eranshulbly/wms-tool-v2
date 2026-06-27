"""user_auth module.

Responsibility:
    - Users (accounts, credentials, profiles)
    - Dealers (customer/dealer master data)
    - Roles & permissions
    - Authentication & authorization (login, tokens, password handling)

Owned tables: users, roles, permissions, user_roles, role_permissions,
              refresh_tokens, user_warehouse_access, dealers

Future service boundary: "Identity & Partner Service". Other modules reference
users/dealers by ID only — never via cross-module foreign keys.
"""
