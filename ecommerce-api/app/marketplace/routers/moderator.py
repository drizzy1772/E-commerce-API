


from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.dependencies.idempotency import get_current_user
from app.database import get_sync_db
from pydantic import BaseModel
from app.marketplace.services.moderator_service import (
    claim_version_for_review,
    submit_review,
)

router = APIRouter(prefix='/moderation', tags=['Moderation'])


class ReviewDecisionRequest(BaseModel):
    decision: str
    reason: str | None = None


@router.post("/versions/{version_id}/claim", status_code=status.HTTP_200_OK)
def api_claim_version(
    version_id: int,
    db: Session = Depends(get_sync_db),
    current_user = Depends(get_current_user)
):
    if 'moderator' not in current_user.roles:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Moderator role required"
        )

    try:
        version = claim_version_for_review(db, version_id, current_user.id)
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )

    return version

@router.post("/versions/{version_id}/review", status_code=status.HTTP_200_OK)
def api_submit_review(
    version_id: int,
    body: ReviewDecisionRequest,
    db: Session = Depends(get_sync_db),
    current_user = Depends(get_current_user)
):
    if 'moderator' not in current_user.roles:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Moderator role required"
        )

    try:
        version = submit_review(db, version_id, current_user.id, body.decision, body.reason)
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
    return version