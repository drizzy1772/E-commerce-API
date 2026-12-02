"""update platform fee rate constraint

Revision ID: f188948f7dd6
Revises: 3a38f8287abd
Create Date: 2026-11-08 22:45:33.755347

"""
from typing import Sequence, Union

from alembic import op


# revision identifiers, used by Alembic.
revision: str = 'f188948f7dd6'
down_revision: Union[str, Sequence[str], None] = '3a38f8287abd'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.drop_constraint(
        "check_fee_rate_bounds",
        "prompt_orders",
        type_="check"
    )

    op.create_check_constraint(
        "check_fee_rate_bounds",
        "prompt_orders",
        "platform_fee_rate > 0 AND platform_fee_rate < 1"
    )


def downgrade() -> None:
    op.drop_constraint(
        "check_fee_rate_bounds",
        "prompt_orders",
        type="check"
    )


    op.create_check_constraint(
        "check_fee_rate_bounds",
        "prompt_orders",
        "platform_fee_rate >= 0 AND platform_fee_rate < 1"
    )