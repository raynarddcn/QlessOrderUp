"""stall hidden by the administrator

Adds the flag an administrator uses to keep a stall out of the customers'
way -- for instance while it is being renovated. The vendor still sees it.

Revision ID: dd96f759c8bc
Revises: a44e6388d6c6
Create Date: 2026-12-26
"""

from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = 'dd96f759c8bc'
down_revision: Union[str, None] = 'a44e6388d6c6'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # SQLite cannot add a NOT NULL column with a default, so the table is
    # rebuilt instead.
    with op.batch_alter_table('stalls', schema=None) as batch_op:
        batch_op.add_column(
            sa.Column('hidden', sa.Boolean(), nullable=False, server_default=sa.false())
        )
        batch_op.create_index(batch_op.f('ix_stalls_hidden'), ['hidden'], unique=False)


def downgrade() -> None:
    with op.batch_alter_table('stalls', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_stalls_hidden'))
        batch_op.drop_column('hidden')
