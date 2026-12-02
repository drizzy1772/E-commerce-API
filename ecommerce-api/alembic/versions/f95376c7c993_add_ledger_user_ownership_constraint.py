"""add ledger user ownership constraint

Revision ID: f95376c7c993
Revises: f188948f7dd6
Create Date: 2026-11-14 14:40:39.805202

"""
from typing import Sequence, Union

from alembic import op


# revision identifiers, used by Alembic.
revision: str = 'f95376c7c993'
down_revision: Union[str, Sequence[str], None] = 'f188948f7dd6'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_check_constraint(
        "check_ledger_user_ownership",
        "prompt_ledger_entries",
        "(entry_type = 'platform_fee' AND user_id IS NULL) OR "
        "(entry_type != 'platform_fee' AND user_id IS NOT NULL)",
    )


def downgrade() -> None:
    op.drop_constraint(
        "check_ledger_user_ownership",
        "prompt_ledger_entries",
        type_="check"
    )