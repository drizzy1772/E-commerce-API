

import os
import time
from decimal import Decimal

import pytest
from sqlalchemy import select, text

from app.config import settings
from app.marketplace.enums import (
    ListingStatus,
    PromptOrderStatus,
    VersionStatus,
)
from app.marketplace.models import (
    PromptListing,
    PromptOrder,
    PromptVersion,
)
from app.marketplace.services.buyer_service import create_checkout_session
from app.marketplace.stripe_client import stripe_client


@pytest.fixture(scope="module", autouse=True)
def stripe_integration():
    if os.getenv("RUN_STRIPE_INTEGRATION") != "1":
        pytest.skip(
            "set RUN_STRIPE_INTEGRATION=1 to run Stripe integration tests."
        )

    if not settings.STRIPE_SECRET_KEY:
        pytest.fail("settings.STRIPE_SECRET_KEY is missing/empty")

    if settings.STRIPE_SECRET_KEY.startswith("sk_live_"):
        pytest.fail("set RUN_STRIPE_INTEGRATION=1 Live Stripe key (sk_live_) is not allowed")

    if not settings.STRIPE_SECRET_KEY.startswith("sk_test_"):
        pytest.fail("set RUN_STRIPE_INTEGRATION=1 stripe key must be started with sk_test_")

    if stripe_client is None:
        pytest.fail("stripe client is invalid")

@pytest.fixture
def unique_order_sequence(sync_db_session):
    start_val = (int(time.time() * 1000) % 100_000_000) + 10_000

    sync_db_session.execute(
        text(
            "SELECT setval('prompt_orders_id_seq', :start_val, false)"
        ),
        {"start_val": start_val},
    )

    sync_db_session.commit()

@pytest.mark.stripe_integration
def test_create_checkout_session_success(
    sync_db_session,
    seller,
    buyer,
    unique_order_sequence
):
    listing = PromptListing(
        seller_id=seller.id,
        title="Test listing",
        public_description="Test description",
        price=Decimal("100.00"),
        status=ListingStatus.ACTIVE
    )

    sync_db_session.add(listing)
    sync_db_session.flush()

    version = PromptVersion(
        listing_id=listing.id,
        version=1,
        prompt_text="Test prompt text",
        current_hash="a" * 64,
        status=VersionStatus.APPROVED
    )

    sync_db_session.add(version)
    sync_db_session.flush()
    listing.current_version_id = version.id
    sync_db_session.flush()

    result = create_checkout_session(db=sync_db_session, buyer_id=buyer.id, version_id=version.id)

    assert result["amount"] == Decimal("100.00")
    assert result["status"] == PromptOrderStatus.PENDING
    assert result["checkout_url"].startswith("https://checkout.stripe.com/")


    stmt = select(PromptOrder).filter(
        PromptOrder.id == result["order_id"],
    )
    order = sync_db_session.execute(stmt).scalar_one_or_none()

    assert order is not None
    assert order.buyer_id == buyer.id
    assert order.seller_id == seller.id
    assert order.version_id == version.id
    assert order.purchase_price == Decimal("100.00")
    assert order.status == PromptOrderStatus.PENDING
    assert order.checkout_session_id.startswith("cs_test_")


@pytest.mark.stripe_integration
def test_create_checkout_session_resumes_incomplete_pending_order(
    sync_db_session,
    seller,
    buyer,
    unique_order_sequence
):
    listing = PromptListing(
        seller_id=seller.id,
        title="Test listing",
        public_description="Test description",
        price=Decimal("50.00"),
        status=ListingStatus.ACTIVE
    )

    sync_db_session.add(listing)
    sync_db_session.flush()

    version = PromptVersion(
        listing_id=listing.id,
        version=1,
        prompt_text="Test prompt text",
        current_hash="a" * 64,
        status=VersionStatus.APPROVED
    )


    sync_db_session.add(version)
    sync_db_session.flush()
    listing.current_version_id = version.id
    sync_db_session.flush()

    

    existing_order = PromptOrder(
        buyer_id=buyer.id,
        seller_id=seller.id,
        version_id=version.id,
        purchase_price=Decimal("50.00"),
        platform_fee_rate=Decimal("0.10"),
        status=PromptOrderStatus.PENDING,
        checkout_session_id=None,
        payment_intent_id=None
    )

    sync_db_session.add(existing_order)
    sync_db_session.flush()
    existing_order_id = existing_order.id


    result = create_checkout_session(
        db=sync_db_session,
        buyer_id=buyer.id,
        version_id=version.id
    )

    assert result["order_id"] == existing_order_id
    assert result["checkout_url"].startswith("https://checkout.stripe.com/")
    assert result["status"] == PromptOrderStatus.PENDING

    stmt = select(PromptOrder).where(PromptOrder.buyer_id == buyer.id, PromptOrder.version_id == version.id)
    orders = sync_db_session.execute(stmt).scalars().all()

    assert len(orders) == 1
    assert orders[0].id == existing_order_id
    assert orders[0].checkout_session_id is not None
    assert orders[0].checkout_session_id.startswith("cs_test_")