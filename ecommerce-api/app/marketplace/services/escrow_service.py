




from datetime import datetime, timezone, timedelta
from sqlalchemy.orm import Session
from sqlalchemy import select

from app.marketplace.models import PromptOrder
from app.marketplace.enums import PromptOrderStatus



def auto_release_funds(db: Session) -> int:
    now = datetime.now(timezone.utc)

    stmt = (
        select(PromptOrder)
        .where(PromptOrder.status == PromptOrderStatus.PAID_HELD)
        .filter(PromptOrder.verification_deadline <= now )
        .with_for_update(skip_locked=True)
    )

    orders = db.execute(stmt).scalars().all()

    for order in orders:
        order.status = PromptOrderStatus.RELEASED
        order.released_at = datetime.now(timezone.utc)

    db.commit()

    return len(orders)