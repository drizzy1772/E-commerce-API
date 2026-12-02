"""add released_at to prompt orders

Revision ID: bbacda2b2aab
Revises: f95376c7c993
Create Date: 2026-11-14 23:50:00.704342

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'bbacda2b2aab'
down_revision: Union[str, Sequence[str], None] = 'f95376c7c993'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        'prompt_orders',
        sa.Column('released_at', sa.DateTime(timezone=True), nullable=True)
    )

def downgrade() -> None:
    op.drop_column('prompt_orders', 'released_at')