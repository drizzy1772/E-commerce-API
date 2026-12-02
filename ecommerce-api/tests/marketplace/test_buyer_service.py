


from decimal import Decimal

import pytest
from sqlalchemy import select

from app.marketplace.enums import (
    LedgerEntryType,
    ListingStatus,
    PromptOrderStatus,
    VersionStatus,
)
from app.marketplace.exceptions import (
    ActiveOrderExistsError,
    InvalidOrderStatusError,
    ListingInactiveError,
    OrderNotFoundError,
    PromptVersionNotFoundError,
    SelfPurchaseNotAllowedError,
)
from app.marketplace.models import (
    PromptLedgerEntry,
    PromptListing,
    PromptOrder,
    PromptVersion,
)
from app.marketplace.services.buyer_service import (
    create_checkout_session,
    get_purchased_prompt,
    process_payment_success,
)



def test_create_checkout_session_rejects_self_purchase(
        sync_db_session,
        seller
    ):
    listing = PromptListing(
        seller_id=seller.id,
        title="Test prompt",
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

    with pytest.raises(SelfPurchaseNotAllowedError):
        create_checkout_session(
            db=sync_db_session,
            buyer_id=seller.id,
            version_id=version.id
        )

def test_create_checkout_session_rejects_inactive_listing_and_unapproved_version(
        sync_db_session,
        seller,
        buyer
    ):
    listing_inactive = PromptListing(
        seller_id=seller.id,
        title="Test prompt",
        public_description="Test description",
        price=Decimal("100.00"),
        status=ListingStatus.WITHDRAWN
    )
    
    sync_db_session.add(listing_inactive)
    sync_db_session.flush()

    version_a = PromptVersion(
        listing_id=listing_inactive.id,
        version=1,
        prompt_text="Test prompt text",
        current_hash="a" * 64,
        status=VersionStatus.APPROVED
    )

    sync_db_session.add(version_a)
    sync_db_session.flush()
    listing_inactive.current_version_id = version_a.id
    sync_db_session.flush()

    with pytest.raises(ListingInactiveError):
        create_checkout_session(
            db=sync_db_session,
            buyer_id=buyer.id,
            version_id=version_a.id
        )

    listing_active = PromptListing(
        seller_id=seller.id,
        title="Test prompt",
        public_description="Test description",
        price=Decimal("100.00"),
        status=ListingStatus.ACTIVE
    )

    sync_db_session.add(listing_active)
    sync_db_session.flush()

    version_b = PromptVersion(
        listing_id=listing_active.id,
        version=1,
        prompt_text="Test prompt text",
        current_hash="a" * 64,
        status=VersionStatus.IN_REVIEW
    )

    sync_db_session.add(version_b)
    sync_db_session.flush()
    listing_active.current_version_id = version_b.id
    sync_db_session.flush()

    with pytest.raises(PromptVersionNotFoundError):
        create_checkout_session(
            db=sync_db_session,
            buyer_id=buyer.id,
            version_id=version_b.id
        )

def test_create_checkout_session_rejects_when_active_order_exists(
        sync_db_session,
        seller,
        buyer
    ):

    listing = PromptListing(
        seller_id=seller.id,
        title="Test prompt",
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

    order = PromptOrder(
        buyer_id=buyer.id,
        seller_id=seller.id,
        version_id=version.id,
        purchase_price=Decimal("100.00"),
        platform_fee_rate=Decimal("0.10"),
        status=PromptOrderStatus.PENDING,
        checkout_session_id="cs_test_existing_123"
    )

    sync_db_session.add(order)
    sync_db_session.flush()

    with pytest.raises(ActiveOrderExistsError):
        create_checkout_session(
            db=sync_db_session,
            buyer_id=buyer.id,
            version_id=version.id
        )

def test_process_payment_success_creates_ledger_entries_and_holds_funds(
    sync_db_session,
    seller,
    buyer
):
    listing = PromptListing(
        seller_id=seller.id,
        title="Test prompt",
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

    order = PromptOrder(
        buyer_id=buyer.id,
        seller_id=seller.id,
        version_id=version.id,
        purchase_price=Decimal("100.00"),
        platform_fee_rate=Decimal("0.10"),
        status=PromptOrderStatus.PENDING,
        checkout_session_id="cs_test_existing_123"
    )

    sync_db_session.add(order)
    sync_db_session.flush()

    result = process_payment_success(
        db=sync_db_session,
        order_id=order.id
)

    assert result["order_id"] == order.id
    assert result["status"] == PromptOrderStatus.PAID_HELD
    assert result["platform_fee"] == Decimal("10.00")

    order_stmt = select(PromptOrder).where(PromptOrder.id == order.id)
    updated_order = sync_db_session.execute(order_stmt).scalar_one_or_none()

    assert updated_order.status == PromptOrderStatus.PAID_HELD
    assert updated_order.verification_deadline is not None

    entries_stmt = select(PromptLedgerEntry).where(PromptLedgerEntry.order_id == order.id)
    entries = sync_db_session.execute(entries_stmt).scalars().all()

    assert len(entries) == 2

    entries_by_type = {e.entry_type: e for e in entries}
    assert entries_by_type[LedgerEntryType.PLATFORM_FEE].amount == Decimal("10.00")
    assert entries_by_type[LedgerEntryType.PLATFORM_FEE].user_id is None
    assert entries_by_type[LedgerEntryType.SELLER_PAYOUT].amount == Decimal("90.00")
    assert entries_by_type[LedgerEntryType.SELLER_PAYOUT].user_id == seller.id

def test_get_purchased_prompt_success_and_rejects_invalid_status(
        sync_db_session,
        seller,
        buyer
    ):

    listing = PromptListing(
        seller_id=seller.id,
        title="Test prompt",
        public_description="Test description",
        price=Decimal("100.00"),
        status=ListingStatus.ACTIVE
    )
    sync_db_session.add(listing)
    sync_db_session.flush()

    version = PromptVersion(
        listing_id=listing.id,
        version=1,
        prompt_text="Secret system prompt",
        current_hash="a" * 64,
        status=VersionStatus.APPROVED
    )

    sync_db_session.add(version)
    sync_db_session.flush()
    listing.current_version_id = version.id
    sync_db_session.flush()

    order = PromptOrder(
        buyer_id=buyer.id,
        seller_id=seller.id,
        version_id=version.id,
        purchase_price=Decimal("100.00"),
        platform_fee_rate=Decimal("0.10"),
        status=PromptOrderStatus.PENDING,
        checkout_session_id="cs_test_existing_123"
    )

    sync_db_session.add(order)
    sync_db_session.flush()

    with pytest.raises(InvalidOrderStatusError):
        get_purchased_prompt(
            db=sync_db_session,
            buyer_id=buyer.id,
            order_id=order.id
        )

    order.status = PromptOrderStatus.PAID_HELD
    sync_db_session.flush()

    prompt = get_purchased_prompt(
        db=sync_db_session,
        buyer_id=buyer.id,
        order_id=order.id
    )

    assert prompt == "Secret system prompt"

def test_get_purchased_prompt_rejects_wrong_buyer_idor(
    sync_db_session,
    seller,
    buyer
):
    listing = PromptListing(
        seller_id=seller.id,
        title="Test prompt",
        public_description="Test description",
        price=Decimal("100.00"),
        status=ListingStatus.ACTIVE
    )
    sync_db_session.add(listing)
    sync_db_session.flush()

    version = PromptVersion(
        listing_id=listing.id,
        version=1,
        prompt_text="Secret system prompt",
        current_hash="a" * 64,
        status=VersionStatus.APPROVED
    )

    sync_db_session.add(version)
    sync_db_session.flush()
    listing.current_version_id = version.id
    sync_db_session.flush()

    order = PromptOrder(
        buyer_id=buyer.id,
        seller_id=seller.id,
        version_id=version.id,
        purchase_price=Decimal("100.00"),
        platform_fee_rate=Decimal("0.10"),
        status=PromptOrderStatus.PAID_HELD,
        checkout_session_id="cs_test_existing_123"   
    )

    sync_db_session.add(order)
    sync_db_session.flush()

    with pytest.raises(OrderNotFoundError):
        get_purchased_prompt(
            db=sync_db_session,
            buyer_id=seller.id,
            order_id=order.id
        )