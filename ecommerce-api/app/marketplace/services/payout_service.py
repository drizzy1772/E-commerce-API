


from decimal import Decimal
from sqlalchemy.orm import Session
from sqlalchemy import select, func

from app.marketplace.models import PromptLedgerEntry, PromptOrder
from app.marketplace.enums import LedgerEntryType, PromptOrderStatus


def get_seller_balance(db: Session, seller_id: int) -> Decimal:

    total_amount_expression = func.sum(PromptLedgerEntry.amount)
    stmt = (
        select(total_amount_expression)
        .join(
            PromptOrder,
            PromptLedgerEntry.order_id == PromptOrder.id)
        .filter(
            PromptOrder.status == PromptOrderStatus.RELEASED
        )
        .where(
            PromptLedgerEntry.user_id == seller_id,
            PromptLedgerEntry.entry_type == LedgerEntryType.SELLER_PAYOUT
        )
    )

    result = db.execute(stmt).scalar_one()

    if result is None:
        return Decimal("0.00")
    else:
        return result