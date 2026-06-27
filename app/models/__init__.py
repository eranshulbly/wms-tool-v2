# Aggregates every module's ORM models so Alembic autogenerate can discover them
# via Base.metadata. Each module owns its own models.py; import them here.
# alembic/env.py imports this package.

from app.modules.assignment import models as assignment_models
from app.modules.catalog import models as catalog_models
from app.modules.inventory import models as inventory_models
from app.modules.order import models as order_models
from app.modules.user_auth import models as user_auth_models

# Re-exported so Alembic (via Base.metadata) sees every module's tables.
__all__ = [
    "user_auth_models",
    "catalog_models",
    "order_models",
    "inventory_models",
    "assignment_models",
]
