



import pytest
from datetime import datetime, timezone, timedelta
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
    LedgerEntryType
)

from sqlalchemy import select
from app.marketplace.services.escrow_service import auto_release_funds
from app.marketplace.services.buyer_service import process_payment_success


@pytest.mark.asyncio
async def test_expired_deadline_releases_funds(
    sync_db_session,
    buyer,
    seller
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

    order = PromptOrder(
        buyer_id=buyer.id,
        seller_id=seller.id,
        version_id=version.id,
        purchase_price=Decimal("100.00"),
        platform_fee_rate=Decimal("0.10"),
        status=PromptOrderStatus.PAID_HELD,
        verification_deadline= datetime.now(timezone.utc) - timedelta(hours=1)
    )

    sync_db_session.add(order)
    sync_db_session.flush()

    released_count = auto_release_funds(sync_db_session)

    assert released_count == 1

    assert order.status == PromptOrderStatus.RELEASED

    assert order.released_at is not None

    save_released_at = order.released_at

    released_fund = auto_release_funds(sync_db_session)

    assert released_fund == 0

    assert order.status == PromptOrderStatus.RELEASED

    assert save_released_at == order.released_at

    assert order.released_at is not None

@pytest.mark.asyncio
async def test_future_deadline_does_not_release_funds(
    sync_db_session,
    buyer,
    seller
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

    order = PromptOrder(
        buyer_id=buyer.id,
        seller_id=seller.id,
        version_id=version.id,
        purchase_price = Decimal("100.00"),
        platform_fee_rate = Decimal("0.10"),
        status = PromptOrderStatus.PAID_HELD,
        verification_deadline=datetime.now(timezone.utc) + timedelta(hours=1)
    )

    sync_db_session.add(order)
    sync_db_session.flush()

    released_count = auto_release_funds(sync_db_session)

    assert released_count == 0

    assert order.status == PromptOrderStatus.PAID_HELD

    assert order.released_at is None

@pytest.mark.asyncio
async def test_payment_sets_verification_deadline_and_creates_ledger_entries(
    sync_db_session,
    buyer,
    seller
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

    order = PromptOrder(

        buyer_id=buyer.id,
        seller_id=seller.id,
        version_id=version.id,
        purchase_price=Decimal("100.00"),
        platform_fee_rate=Decimal("0.10"),
        status=PromptOrderStatus.PENDING
    )

    sync_db_session.add(order)
    sync_db_session.flush()


    payment_started_at = datetime.now(timezone.utc)

    payment_result = process_payment_success(sync_db_session, order.id)

    payment_finished_at = datetime.now(timezone.utc)

    stmt = select(PromptLedgerEntry).where(PromptLedgerEntry.order_id == order.id)

    ledger_entries = sync_db_session.execute(stmt).scalars().all()

    assert len(ledger_entries) == 2

    platform_entry = next(
        (
            entry
            for entry in ledger_entries
            if entry.entry_type == LedgerEntryType.PLATFORM_FEE
        ),
        None
    )

    seller_entry = next(
        (
            entry
            for entry in ledger_entries
            if entry.entry_type == LedgerEntryType.SELLER_PAYOUT
        ),
        None
    )

    assert platform_entry is not None

    assert seller_entry is not None

    assert platform_entry.amount == Decimal("10.00")

    assert platform_entry.user_id is None

    assert seller_entry.amount == Decimal("90.00")

    assert seller_entry.user_id == seller.id

    assert order.status == PromptOrderStatus.PAID_HELD

    assert order.verification_deadline is not None


    assert (
        payment_started_at + timedelta(hours=72)
        <= order.verification_deadline
        <= payment_finished_at + timedelta(hours=72)
    )


@pytest.mark.asyncio
async def test_order_without_deadline_is_not_released(
    sync_db_session,
    seller,
    buyer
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

    order = PromptOrder(
        buyer_id=buyer.id,
        seller_id=seller.id,
        version_id=version.id,
        purchase_price=Decimal("100.00"),
        platform_fee_rate=Decimal("0.10"),
        status=PromptOrderStatus.PAID_HELD,
        verification_deadline=None
    )

    sync_db_session.add(order)
    sync_db_session.flush()

    released_count = auto_release_funds(sync_db_session)

    

    assert released_count == 0
    assert order.status == PromptOrderStatus.PAID_HELD
    assert order.released_at is None

@pytest.mark.asyncio
async def test_deadline_equal_to_now_is_released(
    sync_db_session,
    seller,
    buyer,
    monkeypatch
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

    fixed_now = datetime(2026, 1, 1, 12, 0, 0, tzinfo=timezone.utc)

    order = PromptOrder(
        buyer_id=buyer.id,
        seller_id=seller.id,
        version_id=version.id,
        purchase_price=Decimal("100.00"),
        platform_fee_rate=Decimal("0.10"),
        status=PromptOrderStatus.PAID_HELD,
        verification_deadline=fixed_now
    )

    sync_db_session.add(order)
    sync_db_session.flush()

    class FrozenDateTime(datetime):
        @classmethod
        def now(cls, tz=None):
            return fixed_now

    monkeypatch.setattr(
        "app.marketplace.services.escrow_service.datetime",
        FrozenDateTime
    )

    released_count = auto_release_funds(sync_db_session)

    assert released_count == 1
    assert order.status == PromptOrderStatus.RELEASED

    assert order.released_at == fixed_now