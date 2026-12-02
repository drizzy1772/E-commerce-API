


import hashlib
import os
import uuid
from typing import Optional

from sqlalchemy.orm import Session
from sqlalchemy import select, func

from app.marketplace.models import PromptEvidence, PromptListing, PromptVersion
from app.marketplace.schemas.seller import CreateListingRequest
from app.marketplace.enums import EvidenceType, EvidenceVisibility, VersionStatus, ListingStatus
from fastapi import UploadFile
from app.marketplace.schemas.version import CreateVersionRequest
from app.models.models import User
from app.services.storage import save_evidence_file
from decimal import Decimal


def create_listing(db: Session, seller_id: int, data: CreateListingRequest) -> PromptListing:
    if data.price < Decimal("0.05"):
        raise ValueError("Minimal price")
    
    prompt_hash = hashlib.sha256(data.initial_prompt_text.encode('utf-8')).hexdigest()

    listing = PromptListing(
        status=ListingStatus.DRAFT,
        title=data.title,
        public_description=data.public_description,
        price=data.price,
        seller_id=seller_id
    )


    db.add(listing)
    db.flush()


    version = PromptVersion(
        listing_id=listing.id,
        status=VersionStatus.DRAFT,
        version=1,
        prompt_text=data.initial_prompt_text,
        current_hash=prompt_hash
    )

    
    db.add(version)
    db.flush()
    
    listing.current_version_id = version.id

    db.commit()
    db.refresh(listing)

    return listing

def add_evidence(
        db: Session,
        version: PromptVersion,
        evidence_type: EvidenceType,
        visibility: EvidenceVisibility,
        model_used: str,
        url: Optional[str] = None,
        file: Optional[UploadFile] = None,
):
    content_hash = hashlib.sha256()
    storage_key = None

    if (file is None and url is None) or (file is not None and url is not None):
        raise ValueError("You cant call a service without a source of proof or with two sources at the same time")

    
    if file is not None:
        unique_key = uuid.uuid4().hex
        extension = os.path.splitext(file.filename or "")[1]
        storage_key = unique_key + extension

        chunk = file.file.read(65536)
        while chunk:
            content_hash.update(chunk)
            chunk = file.file.read(65536)

        content_hash = content_hash.hexdigest()
        file.file.seek(0)

    elif url is not None:
        content_hash = hashlib.sha256(url.encode()).hexdigest()

    prompt_evidence = PromptEvidence(
        prompt_hash = version.current_hash,
        type=evidence_type,
        visibility=visibility,
        model_used=model_used,
        url=url,
        storage_key=storage_key,
        content_hash=content_hash,
        version_id=version.id
    )

    db.add(prompt_evidence)

    try:
        db.flush()

        if file is not None:
            save_evidence_file(file, storage_key)

        db.commit()
        db.refresh(prompt_evidence)
    except Exception as e:
        db.rollback()
        raise ValueError(f"Error: the proof is none: {str(e)}")
    
    return prompt_evidence


def submit_version(db: Session, version_id: int, seller_id: int) -> PromptVersion:
    stmt = (
        select(PromptVersion)
        .join(PromptListing, PromptVersion.listing_id == PromptListing.id)
        .where(PromptVersion.id == version_id)
        .where(PromptListing.seller_id == seller_id)
        .with_for_update()
    )

    result = db.execute(stmt).scalar_one_or_none()

    if result is None:
        raise ValueError("Version not found or access denied")

    if result.status not in [VersionStatus.DRAFT, VersionStatus.CHANGES_REQUESTED]:
        raise ValueError(f"Cannot submit version in status {result.status}")

    stmt2 = ( 
        select(func.count(PromptEvidence.id))
        .filter(PromptEvidence.version_id == result.id)
    )

    evidence_count = db.execute(stmt2).scalar_one()

    if evidence_count == 0:
        raise ValueError("Must attach at least one piece of evidence before submitting")

    result.status = VersionStatus.SUBMITTED

    db.commit()
    db.refresh(result)
    return result


def create_version(db: Session, listing_id: int, seller_id: int, data: CreateVersionRequest):
    stmt = (
        select(PromptListing)
        .where(PromptListing.id == listing_id, PromptListing.seller_id == seller_id)
        .with_for_update()
    )

    listing = db.execute(stmt).scalar_one_or_none()

    if listing is None:
        raise ValueError("Listing not found or access denied")

    version_stmt = (
        select(func.max(PromptVersion.version))
        .where(PromptVersion.listing_id == listing_id)
    )

    last_version = db.execute(version_stmt).scalar_one()

    next_version = 1 if last_version is None else last_version + 1

    prompt_hash = hashlib.sha256(data.prompt_text.encode()).hexdigest()

    prompt_version = PromptVersion(
        listing_id=listing.id,
        version=next_version,
        prompt_text=data.prompt_text,
        current_hash=prompt_hash,
        status=VersionStatus.DRAFT
    )

    db.add(prompt_version)
    db.flush()

    db.commit()
    db.refresh(prompt_version)

    return prompt_version

def get_visible_evidence(
    db: Session,
    version_id: int,
    requesting_user: User | None
) -> list[PromptEvidence]:
    stmt = (
        select(PromptVersion)
        .join(PromptListing, PromptVersion.listing_id == PromptListing.id)
        .where(PromptVersion.id == version_id)
    )

    version = db.execute(stmt).scalar_one_or_none()

    if version is None:
        raise ValueError("Version not found")

    is_owner = requesting_user is not None and version.listing.seller_id == requesting_user.id
    is_moderator = requesting_user is not None and "moderator" in requesting_user.roles

    if is_owner or is_moderator:
        stmt = (
            select(PromptEvidence)
            .where(PromptEvidence.version_id == version_id)
        )
    else:
        stmt = (select(PromptEvidence)
        .where(PromptEvidence.visibility == EvidenceVisibility.PUBLIC)
        .where(PromptEvidence.version_id == version_id)
    )
    evidence = db.execute(stmt).scalars().all()

    return evidence

def get_evidence_item(
    db: Session,
    version_id: int,
    evidence_id: int,
    requesting_user: User
) -> PromptEvidence:

    evidence_list = get_visible_evidence(db, version_id, requesting_user)

    for evidence in evidence_list:
        if evidence.id == evidence_id:
            return evidence
    raise ValueError("Evidence not found")