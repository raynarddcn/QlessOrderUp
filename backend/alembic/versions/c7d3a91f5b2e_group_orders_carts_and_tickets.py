"""group orders: a group cart, a dish's owner and a repayment tick

M7 needs four things the frozen schema did not have:

* ``carts.group_id`` -- a cart that belongs to a group, so a member's
  dishes are kept apart from their own,
* ``ticket_items.added_by`` -- who ordered which dish, so a host who pays
  for everybody still gets the dishes bagged by name,
* ``group_participants.repaid_at`` -- the tick that says a member has paid
  the host back,
* ``holds.order_id`` -- the order a hold belongs to, so the hold is found
  for the right order even when the same person has more than one.

All four are additive: every existing row keeps working.

Revision ID: c7d3a91f5b2e
Revises: dd96f759c8bc
Create Date: 2026-12-26
"""

from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = 'c7d3a91f5b2e'
down_revision: Union[str, None] = 'dd96f759c8bc'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table('carts', schema=None) as batch_op:
        batch_op.add_column(
            sa.Column('group_id', sa.Integer(), nullable=True)
        )
        batch_op.create_foreign_key(
            'fk_carts_group_id', 'group_orders', ['group_id'], ['id'], ondelete='CASCADE'
        )
        batch_op.create_index(batch_op.f('ix_carts_group_id'), ['group_id'], unique=False)

    with op.batch_alter_table('ticket_items', schema=None) as batch_op:
        batch_op.add_column(
            sa.Column('added_by', sa.Integer(), nullable=True)
        )
        batch_op.create_foreign_key(
            'fk_ticket_items_added_by', 'users', ['added_by'], ['id'], ondelete='SET NULL'
        )
        batch_op.create_index(batch_op.f('ix_ticket_items_added_by'), ['added_by'], unique=False)

    with op.batch_alter_table('group_participants', schema=None) as batch_op:
        batch_op.add_column(
            sa.Column('repaid_at', sa.DateTime(), nullable=True)
        )

    with op.batch_alter_table('holds', schema=None) as batch_op:
        batch_op.add_column(
            sa.Column('order_id', sa.Integer(), nullable=True)
        )
        batch_op.create_foreign_key(
            'fk_holds_order_id', 'orders', ['order_id'], ['id'], ondelete='CASCADE'
        )
        batch_op.create_index(batch_op.f('ix_holds_order_id'), ['order_id'], unique=False)


def downgrade() -> None:
    with op.batch_alter_table('holds', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_holds_order_id'))
        batch_op.drop_constraint('fk_holds_order_id', type_='foreignkey')
        batch_op.drop_column('order_id')

    with op.batch_alter_table('group_participants', schema=None) as batch_op:
        batch_op.drop_column('repaid_at')

    with op.batch_alter_table('ticket_items', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_ticket_items_added_by'))
        batch_op.drop_constraint('fk_ticket_items_added_by', type_='foreignkey')
        batch_op.drop_column('added_by')

    with op.batch_alter_table('carts', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_carts_group_id'))
        batch_op.drop_constraint('fk_carts_group_id', type_='foreignkey')
        batch_op.drop_column('group_id')
