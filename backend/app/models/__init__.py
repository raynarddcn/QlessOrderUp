"""SQLAlchemy ORM models.

Each module here owns one slice of the schema described in docs/schema.md.
Importing this package registers every model with ``Base.metadata``, which is
what Alembic autogeneration relies on.
"""

from app.db.base import Base

__all__ = ["Base"]
