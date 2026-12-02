




from sqlalchemy.orm import Session
from sqlalchemy import select
from app.marketplace.models import PromptVersion
from app.marketplace.enums import VersionStatus, ListingStatus
from datetime import datetime, timezone
from app.marketplace.models import PromptVersion, ModerationReview, PromptListing

def claim_version_for_review(db: Session, version_id: int, moderator_id: int) -> PromptVersion:
    stmt = select(PromptVersion).where(PromptVersion.id == version_id).with_for_update()

    version = db.execute(stmt).scalar_one_or_none()

    if version is None:
        raise ValueError("Version not found")

    if version.status != VersionStatus.SUBMITTED:
        raise ValueError("Version is not available for review")

    version.status = VersionStatus.IN_REVIEW

    version.claimed_by_id = moderator_id

    version.claimed_at = datetime.now(timezone.utc)

    db.commit()
    db.refresh(version)

    return version

def submit_review(db: Session, version_id: int, moderator_id: int, decision: str, reason: str | None) -> PromptVersion:
    stmt = (
        select(PromptVersion, PromptListing)
        .join(PromptListing, PromptVersion.listing_id == PromptListing.id)
        .where(PromptVersion.id == version_id)
        .with_for_update()
    )

    result = db.execute(stmt).first()

    if result is None:
        raise ValueError("Version not found")


    version, listing = result

    if version is None:
        raise ValueError("Version not found")

    VALID_DECISIONS = {
        "approved",
        "rejected",
        "changes_requested"
    }

    if decision not in VALID_DECISIONS:
        raise ValueError("Invalid moderation decision")

    if version.status != VersionStatus.IN_REVIEW:
        raise ValueError("Version is not in review")


    review = ModerationReview(
        version_id=version_id,
        moderator_id=moderator_id,
        decision=decision,
        reason=reason,
    )
    db.add(review)

    version.status = VersionStatus(decision)



    if version.status == VersionStatus.APPROVED:
        listing.status = ListingStatus.ACTIVE
        listing.current_version_id = version.id

    db.commit()
    db.refresh(version)
    
    return version