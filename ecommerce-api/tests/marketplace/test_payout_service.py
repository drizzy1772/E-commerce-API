



import pytest
from decimal import Decimal

from app.marketplace.models import (
    PromptListing,
    PromptVersion,
    PromptOrder,
    PromptLedgerEntry,
)

from app.marketplace.enums import (
    ListingStatus,
    VersionStatus,
    PromptOrderStatus,
    LedgerEntryType,
)

from app.marketplace.services.payout_service import get_seller_balance


@pytest.mark.asyncio
async def test_held_order_is_excluded_from_seller_balance(
    sync_db_session,
    buyer,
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

    order = PromptOrder(
        buyer_id=buyer.id,
        seller_id=seller.id,
        version_id=version.id,
        purchase_price=Decimal("100.00"),
        platform_fee_rate=Decimal("0.10"),
        status=PromptOrderStatus.PAID_HELD
    )

    sync_db_session.add(order)
    sync_db_session.flush()

    ledger = PromptLedgerEntry(
        user_id=seller.id,
        order_id=order.id,
        amount=Decimal("90.00"),
        entry_type=LedgerEntryType.SELLER_PAYOUT
    )

    sync_db_session.add(ledger)
    sync_db_session.flush()

    balance = get_seller_balance(sync_db_session, seller.id)

    assert balance == Decimal("0.00")


@pytest.mark.asyncio
async def test_released_order_is_included_in_seller_balance(
    sync_db_session,
    buyer,
    seller
):
    listing = PromptListing(
        seller_id=seller.id,
        status=ListingStatus.ACTIVE,
        price=Decimal("100.00"),
        title="Test listing",
        public_description="Test description"
    )

    sync_db_session.add(listing)
    sync_db_session.flush()

    version = PromptVersion(
        status=VersionStatus.APPROVED,
        version=1,
        current_hash="a" * 64,
        listing_id=listing.id,
        prompt_text="Test prompt text"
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
        status=PromptOrderStatus.RELEASED
    )

    sync_db_session.add(order)
    sync_db_session.flush()
    

    ledger = PromptLedgerEntry(
        user_id=seller.id,
        order_id=order.id,
        amount=Decimal("90.00"),
        entry_type=LedgerEntryType.SELLER_PAYOUT
    )

    sync_db_session.add(ledger)
    sync_db_session.flush()

    balance = get_seller_balance(
        sync_db_session,
        seller.id
    )

    assert balance == Decimal("90.00")