from app.marketplace.exceptions import (
    PromptVersionNotFoundError,
    ListingInactiveError,
    SelfPurchaseNotAllowedError,
    ActiveOrderExistsError,
    OrderNotFoundError,
    InvalidOrderStatusError,
)

from app.marketplace.models import (
    PromptVersion,
    PromptListing,
    PromptOrder,
    PromptLedgerEntry,
)

from app.marketplace.enums import (
    ListingStatus,
    PromptOrderStatus,
    LedgerEntryType,
    VersionStatus,
)

from sqlalchemy.orm import Session
from sqlalchemy import select

from datetime import datetime, timezone, timedelta

from sqlalchemy.exc import IntegrityError

from decimal import Decimal, ROUND_HALF_UP

from app.config import settings

from app.marketplace.stripe_client import stripe_client


PLATFORM_FEE_RATE = Decimal("0.10")


def create_checkout_session(db: Session, buyer_id: int, version_id: int) -> dict:
    stmt = (
        select(PromptListing)
        .join(PromptVersion, PromptVersion.listing_id == PromptListing.id)
        .where(
            PromptVersion.id == version_id,
            PromptVersion.status == VersionStatus.APPROVED,
            PromptListing.current_version_id == PromptVersion.id,
        )
        .with_for_update()
    )

    result = db.execute(stmt).scalars().first()

    if not result:
        raise PromptVersionNotFoundError("Prompt version not found.")

    listing = result

    if listing.status != ListingStatus.ACTIVE:
        raise ListingInactiveError("This listing is not currently active for purchase.")

    if listing.seller_id == buyer_id:
        raise SelfPurchaseNotAllowedError("You cannot purchase your own prompt")

    order_stmt = select(PromptOrder).where(
        PromptOrder.buyer_id == buyer_id,
        PromptOrder.version_id == version_id,
        PromptOrder.status.not_in(
            [
                PromptOrderStatus.ABANDONED,
                PromptOrderStatus.PAYMENT_FAILED,
                PromptOrderStatus.REFUNDED,
            ]
        ),
    )

    existing_order = db.execute(order_stmt).scalars().first()

    if existing_order:
        if (
            existing_order.status == PromptOrderStatus.PENDING
            and existing_order.checkout_session_id is None
        ):
            order = existing_order
        else:
            raise ActiveOrderExistsError(
                "You already have an active order for this prompt."
            )

    else:
        order = PromptOrder(
            buyer_id=buyer_id,
            seller_id=listing.seller_id,
            version_id=version_id,
            purchase_price=listing.price,
            platform_fee_rate=PLATFORM_FEE_RATE,
            status=PromptOrderStatus.PENDING,
        )

        db.add(order)
        db.commit()
        db.refresh(order)

    try:
        unit_amount = int(order.purchase_price * Decimal("100"))

        params = {
            "mode": "payment",
            "success_url": f"{settings.FRONTEND_URL}/checkout/success",
            "cancel_url": f"{settings.FRONTEND_URL}/checkout/cancel",
            "line_items": [
                {
                    "price_data": {
                        "currency": "usd",
                        "product_data": {
                            "name": listing.title,
                        },
                        "unit_amount": unit_amount,
                    },
                    "quantity": 1,
                }
            ],
            "metadata": {"order_id": str(order.id)},
        }

        if not stripe_client:
            raise RuntimeError("Stripe is not configured")

        session = stripe_client.v1.checkout.sessions.create(
            params=params, options={"idempotency_key": f"checkout-{order.id}"}
        )

        order.checkout_session_id = session.id
        db.commit()

    except IntegrityError:
        db.rollback()
        raise ValueError("You already have an active order for this prompt.")
    except Exception:
        db.rollback()
        raise

    return {
        "order_id": order.id,
        "amount": order.purchase_price,
        "status": order.status,
        "message": "Successfully created order",
        "checkout_url": session.url,
    }


def process_payment_success(db: Session, order_id: int) -> dict:
    stmt = select(PromptOrder).where(PromptOrder.id == order_id).with_for_update()

    order = db.execute(stmt).scalar_one_or_none()

    if order is None:
        raise OrderNotFoundError("Order not found")

    if order.status != PromptOrderStatus.PENDING:
        raise InvalidOrderStatusError("Order is not pending")

    platform_fee = (order.purchase_price * order.platform_fee_rate).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP
    )

    if platform_fee <= Decimal("0.00"):
        raise ValueError("Invalid fee")

    seller_amount = order.purchase_price - platform_fee

    if seller_amount <= Decimal("0.00"):
        raise ValueError("Invalid seller amount")

    order.status = PromptOrderStatus.PAID_HELD

    current_time = datetime.now(timezone.utc)
    future_time = current_time + timedelta(hours=72)

    order.verification_deadline = future_time

    platform_entry = PromptLedgerEntry(
        user_id=None,
        order_id=order.id,
        amount=platform_fee,
        entry_type=LedgerEntryType.PLATFORM_FEE,
    )

    seller_entry = PromptLedgerEntry(
        user_id=order.seller_id,
        order_id=order.id,
        amount=seller_amount,
        entry_type=LedgerEntryType.SELLER_PAYOUT,
    )

    db.add_all([platform_entry, seller_entry])

    try:
        db.commit()
    except Exception:
        db.rollback()
        raise

    return {"order_id": order.id, "status": order.status, "platform_fee": platform_fee}


def get_purchased_prompt(db: Session, buyer_id: int, order_id: int) -> str:
    stmt = (
        select(PromptOrder, PromptVersion)
        .join(PromptVersion, PromptOrder.version_id == PromptVersion.id)
        .where(PromptOrder.id == order_id, PromptOrder.buyer_id == buyer_id)
    )

    result = db.execute(stmt).first()

    if result is None:
        raise OrderNotFoundError("Order not found or access denied")

    order, version = result

    valid_statuses = [PromptOrderStatus.PAID_HELD, PromptOrderStatus.RELEASED]
    if order.status not in valid_statuses:
        raise InvalidOrderStatusError("Invalid order status")

    return version.prompt_text
