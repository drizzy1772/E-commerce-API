




from fastapi import status

from app.marketplace.models import PromptListing, PromptVersion

from decimal import Decimal

from app.marketplace.enums import VersionStatus

import pytest

def test_buyer_cannot_submit_review(client, buyer, authenticate_as):
    authenticate_as(buyer)

    response = client.post(
        "/api/v1/moderation/versions/999/review",
        json={
            "decision": "approved",
            "reason": "test"}
    )

    assert response.status_code == status.HTTP_403_FORBIDDEN

@pytest.mark.asyncio
async def test_moderator_can_submit_review(client, moderator, seller, db_session, authenticate_as):
    authenticate_as(moderator)

    listing = PromptListing(
        seller_id=seller.id,
        title="Test listing",
        public_description="Test description",
        price=Decimal("10.00")
    )

    db_session.add(listing)
    await db_session.commit()
    await db_session.refresh(listing)

    version = PromptVersion(
        listing_id=listing.id,
        version=1,
        prompt_text="Test prompt",
        current_hash="a" * 64,
        status=VersionStatus.IN_REVIEW
    )

    db_session.add(version)
    await db_session.commit()
    await db_session.refresh(version)

    response = client.post(
        f"/api/v1/moderation/versions/{version.id}/review",
        json={
            "decision": "approved",
            "reason": "test"
        }
    )

    assert response.status_code == status.HTTP_200_OK

    

