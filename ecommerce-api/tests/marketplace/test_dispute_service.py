



import pytest

from decimal import Decimal

from sqlalchemy import select

from app.marketplace.models import (
    PromptListing,
    PromptVersion,
    PromptOrder,
    PromptLedgerEntry,
    DisputeEvidence,
)

from app.marketplace.enums import (
    ListingStatus,
    VersionStatus,
    PromptOrderStatus,
    LedgerEntryType,
    DisputeResolution,
    EvidenceType,
)

from app.marketplace.services.dispute_service import resolve_dispute


def test_resolve_dispute_favor_buyer(
    sync_db_session,
    buyer,
    seller,
    moderator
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
        status=PromptOrderStatus.DISPUTED
    )

    sync_db_session.add(order)
    sync_db_session.flush()

    evidence = DisputeEvidence(
        order_id=order.id,
        type=EvidenceType.LINK,
        url="https://example.com/evidence",
        caption="Test evidence"
    )

    sync_db_session.add(evidence)
    sync_db_session.flush()

    fee = PromptLedgerEntry(
        user_id=None,
        order_id=order.id,
        amount=Decimal("10.00"),
        entry_type=LedgerEntryType.PLATFORM_FEE
    )

    give_seller_money = PromptLedgerEntry(
        user_id=seller.id,
        order_id=order.id,
        amount=Decimal("90.00"),
        entry_type=LedgerEntryType.SELLER_PAYOUT
    )

    sync_db_session.add_all([fee, give_seller_money])
    sync_db_session.flush()

    result = resolve_dispute(
        db=sync_db_session,
        moderator_id=moderator.id,
        order_id=order.id,
        favor_buyer=True,
        resolution_notes="Buyer dispute approved",
    )



    assert result["new_status"] == PromptOrderStatus.REFUNDED
    assert order.dispute_resolution == DisputeResolution.FAVOR_BUYER
    assert order.dispute_resolved_by_id == moderator.id
    assert order.dispute_resolution_notes == "Buyer dispute approved"

    stmt = (
        select(PromptLedgerEntry)
        .where(PromptLedgerEntry.order_id == order.id)
    )

    ledger_entries = sync_db_session.execute(stmt).scalars().all()

    assert len(ledger_entries) == 4

    entry_types = [entry.entry_type for entry in ledger_entries]

    assert LedgerEntryType.PLATFORM_FEE in entry_types

    assert LedgerEntryType.SELLER_PAYOUT in entry_types

    assert LedgerEntryType.SELLER_PAYOUT_REVERSAL in entry_types

    assert LedgerEntryType.PLATFORM_FEE_REVERSAL in entry_types

    platform_reversal = [entry for entry in ledger_entries if entry.entry_type == LedgerEntryType.PLATFORM_FEE_REVERSAL]

    assert len(platform_reversal) == 1

    verify_amount = platform_reversal[0].amount

    assert verify_amount == Decimal("10.00")

    assert verify_amount > Decimal("0")

    verify_payout = [entry for entry in ledger_entries if entry.entry_type == LedgerEntryType.SELLER_PAYOUT_REVERSAL]

    assert len(verify_payout) == 1

    verify_amount = verify_payout[0].amount

    assert verify_amount == Decimal("90.00")

    assert verify_amount > Decimal("0")

    assert verify_payout[0].user_id == seller.id

def test_resolve_dispute_favor_seller(
    sync_db_session,
    seller,
    buyer,
    moderator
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
        status=PromptOrderStatus.DISPUTED
    )

    sync_db_session.add(order)
    sync_db_session.flush()

    evidence = DisputeEvidence(
        order_id=order.id,
        type=EvidenceType.LINK,
        url="https://example.com/evidence",
        caption="Test evidence"
    )

    sync_db_session.add(evidence)
    sync_db_session.flush()

    fee = PromptLedgerEntry(
        order_id=order.id,
        user_id=None,
        amount=Decimal("10.00"),
        entry_type=LedgerEntryType.PLATFORM_FEE
    )

    give_seller_money = PromptLedgerEntry(
        user_id=seller.id,
        order_id=order.id,
        amount=Decimal("90.00"),
        entry_type=LedgerEntryType.SELLER_PAYOUT
    )

    sync_db_session.add_all([fee, give_seller_money])
    sync_db_session.flush()

    result = resolve_dispute(
        sync_db_session,
        moderator.id,
        order.id,
        favor_buyer=False,
        resolution_notes="Seller provided valid output"
    )

    assert result["new_status"] == PromptOrderStatus.RELEASED
    assert order.status == PromptOrderStatus.RELEASED
    assert order.dispute_resolution == DisputeResolution.FAVOR_SELLER
    assert order.dispute_resolved_by_id == moderator.id
    assert order.dispute_resolution_notes == "Seller provided valid output"
    assert order.dispute_resolved_at is not None

    stmt = (
        select(PromptLedgerEntry)
        .where(PromptLedgerEntry.order_id == order.id)
    )

    ledger_entries = sync_db_session.execute(stmt).scalars().all()

    assert len(ledger_entries) == 2

    entry_types = [entry.entry_type for entry in ledger_entries]

    assert LedgerEntryType.PLATFORM_FEE in entry_types
    assert LedgerEntryType.SELLER_PAYOUT in entry_types
    assert LedgerEntryType.PLATFORM_FEE_REVERSAL not in entry_types
    assert LedgerEntryType.SELLER_PAYOUT_REVERSAL not in entry_types

def test_resolve_dispute_missing_evidence_raises(
    sync_db_session,
    buyer,
    seller,
    moderator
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
        status=PromptOrderStatus.DISPUTED
    )

    sync_db_session.add(order)
    sync_db_session.flush()

    fee = PromptLedgerEntry(
        user_id=None,
        order_id=order.id,
        amount=Decimal("10.00"),
        entry_type=LedgerEntryType.PLATFORM_FEE
    )

    give_seller_money = PromptLedgerEntry(
        user_id=seller.id,
        order_id=order.id,
        amount=Decimal("90.00"),
        entry_type=LedgerEntryType.SELLER_PAYOUT
    )

    sync_db_session.add_all([fee, give_seller_money])
    sync_db_session.flush()

    with pytest.raises(ValueError, match="Dispute evidence not found for this order"):
        resolve_dispute(
            db=sync_db_session,
            moderator_id=moderator.id,
            order_id=order.id,
            favor_buyer=True,
            resolution_notes="Attempt without evidence"
        )

    assert order.status == PromptOrderStatus.DISPUTED

    stmt = (
        select(PromptLedgerEntry)
        .where(PromptLedgerEntry.order_id == order.id)
    )

    ledger_entries = sync_db_session.execute(stmt).scalars().all()
    
    assert len(ledger_entries) == 2


def test_resolve_dispute_missing_ledger_entries_raises(
    sync_db_session,
    buyer,
    seller,
    moderator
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
        status=PromptOrderStatus.DISPUTED
    )
    
    sync_db_session.add(order)
    sync_db_session.flush()

    evidence = DisputeEvidence(
        order_id=order.id,
        type=EvidenceType.LINK,
        url="https://example.com/evidence",
        caption="Test evidence"
    )

    sync_db_session.add(evidence)
    sync_db_session.flush()

    with pytest.raises(ValueError, match="Initial platform fee not found"):
        resolve_dispute(
            db=sync_db_session,
            moderator_id=moderator.id,
            order_id=order.id,
            favor_buyer=True,
            resolution_notes="Attempt without ledger entries"
        )

    assert order.status == PromptOrderStatus.DISPUTED

    stmt = (
        select(PromptLedgerEntry)
        .where(PromptLedgerEntry.order_id == order.id)
    )

    ledger_entries = sync_db_session.execute(stmt).scalars().all()

    assert len(ledger_entries) == 0

def test_resolve_dispute_missing_seller_payout_raises(
    sync_db_session,
    moderator,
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
        status=PromptOrderStatus.DISPUTED
    )
        
    sync_db_session.add(order)
    sync_db_session.flush()

    evidence = DisputeEvidence(
        order_id=order.id,
        type=EvidenceType.LINK,
        url="https://example.com/evidence",
        caption="Test evidence"
    )

    sync_db_session.add(evidence)
    sync_db_session.flush()

    fee = PromptLedgerEntry(
        user_id=None,
        order_id=order.id,
        amount=Decimal("10.00"),
        entry_type=LedgerEntryType.PLATFORM_FEE
    )

    sync_db_session.add(fee)
    sync_db_session.flush()

    with pytest.raises(ValueError, match="Initial seller payout not found"):
        resolve_dispute(
            db=sync_db_session,
            moderator_id=moderator.id,
            order_id=order.id,
            favor_buyer=True,
            resolution_notes="Attempt without evidence",
        )

    assert order.status == PromptOrderStatus.DISPUTED

    stmt = select(PromptLedgerEntry).where(PromptLedgerEntry.order_id == order.id)
    ledger_entries = sync_db_session.execute(stmt).scalars().all()
    assert len(ledger_entries) == 1

def test_resolve_dispute_non_disputed_order_raises(
        sync_db_session,
        moderator,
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
        status=PromptOrderStatus.RELEASED
    )
        
    sync_db_session.add(order)
    sync_db_session.flush()

    evidence = DisputeEvidence(
        order_id=order.id,
        type=EvidenceType.LINK,
        url="https://example.com/evidence",
        caption="Test evidence"
    )

    sync_db_session.add(evidence)
    sync_db_session.flush()

    fee = PromptLedgerEntry(
        user_id=None,
        order_id=order.id,
        amount=Decimal("10.00"),
        entry_type=LedgerEntryType.PLATFORM_FEE
    )
    seller_payout = PromptLedgerEntry(
        user_id=seller.id,
        order_id=order.id,
        amount=Decimal("90.00"),
        entry_type=LedgerEntryType.SELLER_PAYOUT
    )

    sync_db_session.add_all([fee, seller_payout])
    sync_db_session.flush()

    with pytest.raises(ValueError, match="Order status disputed"):
        resolve_dispute(
            db=sync_db_session,
            moderator_id=moderator.id,
            order_id=order.id,
            favor_buyer=True,
            resolution_notes="Attempt without ledger entries"
        )

    assert order.status == PromptOrderStatus.RELEASED

    stmt = select(PromptLedgerEntry).where(PromptLedgerEntry.order_id == order.id)
    ledger_entries = sync_db_session.execute(stmt).scalars().all()
    assert len (ledger_entries) == 2