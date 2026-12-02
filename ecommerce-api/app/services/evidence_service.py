




from sqlalchemy.orm import Session
from sqlalchemy import select
from app.marketplace.models import PromptEvidence, PromptVersion, PromptListing
from app.marketplace.enums import EvidenceVisibility

def get_visible_evidence(db: Session, version_id: int, requesting_user=None):
    query = select(PromptEvidence).where(
        PromptEvidence.version_id == version_id
    )

    is_elevated = False

    if requesting_user and "moderator" in requesting_user.roles:
        is_elevated = True

    elif requesting_user:
        seller_query = (
            select(PromptListing.seller_id)
            .join(PromptVersion, PromptVersion.listing_id == PromptListing.id)
            .where(PromptVersion.id == version_id)
        )
        seller_id = db.execute(seller_query).scalar_one_or_none()


        if seller_id == requesting_user.id:
            is_elevated = True

    if not is_elevated:
        query = query.where(
            PromptEvidence.visibility == EvidenceVisibility.PUBLIC
        )

    result = db.execute(query).scalars().all()

    return result