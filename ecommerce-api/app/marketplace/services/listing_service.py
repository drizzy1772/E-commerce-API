


from sqlalchemy.orm import Session
from sqlalchemy import select, func, or_

from app.marketplace.models import PromptListing
from app.marketplace.enums import ListingStatus



def search_active_listings(
        db: Session,
        search_query: str | None = None,
        page: int = 1,
        page_size: int = 20
) -> dict:

    if page < 1:
        raise ValueError("Page must be at least 1")

    if page_size < 1 or page_size > 100:
        raise ValueError("Page size must be between 1 and 100")

    base_stmt = select(PromptListing).where(PromptListing.status == ListingStatus.ACTIVE)

    if search_query:
        base_stmt = base_stmt.where(
        or_(
            PromptListing.title.ilike(f"%{search_query}%"),
            PromptListing.description.ilike(f"%{search_query}%")
            )
        )

    total_count_stmt = (
        select(func.count())
        .select_from(base_stmt.subquery())
    )
    total_items = db.execute(total_count_stmt).scalar() or 0

    paginated_stmt = (
        base_stmt
        .order_by(PromptListing.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )

    listings = db.execute(paginated_stmt).scalars().all()

    return {
        "items": listings,
        "total": total_items,
        "page": page,
        "page_size": page_size,
        "total_pages": (total_items + page_size - 1) // page_size if page_size > 0 else 0
    }

    