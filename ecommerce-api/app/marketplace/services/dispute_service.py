import os
import uuid
import logging

from datetime import datetime, timezone

from fastapi import UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.marketplace.enums import (
    DisputeResolution,
    EvidenceType,
    LedgerEntryType,
    PromptOrderStatus,
)

from app.marketplace.models import (
    DisputeEvidence,
    PromptLedgerEntry,
    PromptOrder,
)

from app.services.storage import save_evidence_file, delete_evidence_file

logger = logging.getLogger(__name__)


def open_dispute(
    db: Session,
    buyer_id: int,
    order_id: int,
    evidence_type: EvidenceType,
    url: str | None = None,
    file: UploadFile | None = None,
    caption: str | None = None,
) -> dict:

    stmt = (
        select(PromptOrder)
        .where(PromptOrder.id == order_id, PromptOrder.buyer_id == buyer_id)
        .with_for_update()
    )

    order = db.execute(stmt).scalar_one_or_none()

    if order is None:
        raise ValueError("Order not found or access denied")

    if order.status != PromptOrderStatus.PAID_HELD:
        raise ValueError("Only orders held in escrow can be disputed.")

    if url is not None and file is not None:
        raise ValueError("Provide either a URL or a file, not both.")

    if url is None and file is None:
        raise ValueError("A URL or a file must be provided.")

    if evidence_type == EvidenceType.LINK and not url:
        raise ValueError("Error: url was not provided")

    elif (
        evidence_type in [EvidenceType.SCREENSHOT, EvidenceType.CHAT_LOG]
        and file is None
    ):
        raise ValueError("File is required for screenshot or chat log evidence")

    storage_key = None

    try:
        if file is not None:
            _, ext = os.path.splitext(file.filename or "")
            ext = ext.lower()
            allowed_extensions = {
                EvidenceType.SCREENSHOT: {".png", ".jpg", ".jpeg", ".webp"},
                EvidenceType.CHAT_LOG: {".txt", ".pdf"},
            }
            allowed_for_type = allowed_extensions.get(evidence_type, set())

            if ext not in allowed_for_type:
                raise ValueError("Unsupported file extension for this evidence type")

            storage_key = f"{uuid.uuid4().hex}{ext}"
            save_evidence_file(file, storage_key)

        now = datetime.now(timezone.utc)

        evidence = DisputeEvidence(
            order_id=order.id,
            type=evidence_type,
            storage_key=storage_key,
            url=url,
            caption=caption,
            created_at=now,
        )

        order.status = PromptOrderStatus.DISPUTED
        order.disputed_at = now

        db.add(evidence)
        db.commit()
    except Exception:
        db.rollback()

        if storage_key is not None:
            try:
                delete_evidence_file(storage_key)
            except Exception:
                logger.exception("Failed to clean up dispute evidence file")

        raise
    return {
        "order_id": order.id,
        "status": order.status,
        "message": "Dispute opened. Funds are frozen pending moderator preview.",
    }


def resolve_dispute(
    db: Session,
    moderator_id: int,
    order_id: int,
    favor_buyer: bool,
    resolution_notes: str,
) -> dict:

    stmt = select(PromptOrder).where(PromptOrder.id == order_id).with_for_update()

    order = db.execute(stmt).scalar_one_or_none()

    if order is None:
        raise ValueError("Order not found")

    if order.status != PromptOrderStatus.DISPUTED:
        raise ValueError("Order status disputed")

    evidence_stmt = (
        select(DisputeEvidence).where(DisputeEvidence.order_id == order_id).limit(1)
    )

    evidence = db.execute(evidence_stmt).scalar_one_or_none()

    if evidence is None:
        raise ValueError("Dispute evidence not found for this order")

    if favor_buyer:
        platform = select(PromptLedgerEntry).where(
            PromptLedgerEntry.order_id == order_id,
            PromptLedgerEntry.entry_type == LedgerEntryType.PLATFORM_FEE,
        )

        finance = db.execute(platform).scalar_one_or_none()

        if finance is None:
            raise ValueError("Initial platform fee not found")

        platform_fee = finance.amount

        seller = select(PromptLedgerEntry).where(
            PromptLedgerEntry.order_id == order_id,
            PromptLedgerEntry.entry_type == LedgerEntryType.SELLER_PAYOUT,
        )

        finance_seller = db.execute(seller).scalar_one_or_none()

        if finance_seller is None:
            raise ValueError("Initial seller payout not found")

        seller_amount = finance_seller.amount

        platform_reversal = PromptLedgerEntry(
            user_id=None,
            order_id=order.id,
            amount=platform_fee,
            entry_type=LedgerEntryType.PLATFORM_FEE_REVERSAL,
        )

        seller_reversal = PromptLedgerEntry(
            user_id=order.seller_id,
            order_id=order.id,
            amount=seller_amount,
            entry_type=LedgerEntryType.SELLER_PAYOUT_REVERSAL,
        )

        order.status = PromptOrderStatus.REFUNDED

        db.add_all([platform_reversal, seller_reversal])
    else:
        order.status = PromptOrderStatus.RELEASED

    order.dispute_resolution_notes = resolution_notes
    order.dispute_resolved_at = datetime.now(timezone.utc)

    if favor_buyer:
        order.dispute_resolution = DisputeResolution.FAVOR_BUYER
    else:
        order.dispute_resolution = DisputeResolution.FAVOR_SELLER

    order.dispute_resolved_by_id = moderator_id

    try:
        db.commit()
    except Exception:
        db.rollback()
        raise

    return {
        "order_id": order.id,
        "new_status": order.status,
        "refund_issued": favor_buyer,
        "message": "Dispute resolved successfully.",
    }
