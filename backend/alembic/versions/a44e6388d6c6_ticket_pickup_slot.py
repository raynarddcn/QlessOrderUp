"""ticket pickup slot

Adds the pickup time to a ticket, so the vendor knows when an order was
picked for and the no-show rule ("30 minutes after the pickup time") can be
enforced.

Revision ID: a44e6388d6c6
Revises: b50425ce3ca7
Create Date: 2026-12-25 14:40:23.043510
"""

from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = 'a44e6388d6c6'
down_revision: Union[str, None] = 'b50425ce3ca7'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table('tickets', schema=None) as batch_op:
        batch_op.add_column(sa.Column('pickup_slot_id', sa.Integer(), nullable=True))
        batch_op.create_index(batch_op.f('ix_tickets_pickup_slot_id'), ['pickup_slot_id'], unique=False)
        batch_op.create_foreign_key(
            'fk_tickets_pickup_slot',
            'pickup_slots',
            ['pickup_slot_id'],
            ['id'],
            ondelete='SET NULL',
        )

    # The tickets that already exist get their pickup time from the hold
    # that reserved it: the slot of the same stall.
    op.execute(
        """
        UPDATE tickets
        SET pickup_slot_id = (
            SELECT hs.pickup_slot_id
            FROM hold_slots hs
            JOIN holds h ON h.id = hs.hold_id
            JOIN pickup_slots ps ON ps.id = hs.pickup_slot_id
            WHERE ps.stall_id = tickets.stall_id
              AND h.status IN ('active', 'committed')
            ORDER BY hs.id DESC
            LIMIT 1
        )
        WHERE pickup_slot_id IS NULL
        """
    )


def downgrade() -> None:
    with op.batch_alter_table('tickets', schema=None) as batch_op:
        batch_op.drop_constraint('fk_tickets_pickup_slot', type_='foreignkey')
        batch_op.drop_index(batch_op.f('ix_tickets_pickup_slot_id'))
        batch_op.drop_column('pickup_slot_id')
