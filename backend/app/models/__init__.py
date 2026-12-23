"""SQLAlchemy ORM models.

Importing this package registers every model with ``Base.metadata``, which
is what Alembic autogeneration relies on.
"""

from app.db.base import Base
from app.models import catalog, group, order, support, user  # noqa: F401

__all__ = ["Base"]
