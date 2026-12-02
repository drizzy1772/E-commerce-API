





from sqlalchemy.orm import Session
from sqlalchemy import select

from app.marketplace.models import PromptListing
from app.marketplace.enums import ListingStatus

def get_active_listings(db: Session, limit: int = 20, offset: int = 0):
    stmt = select(PromptListing).where(PromptListing.status == ListingStatus.ACTIVE).order_by(PromptListing.id.desc()).limit(limit).offset(offset)

    listings = db.execute(stmt).scalars().all()

    return listings