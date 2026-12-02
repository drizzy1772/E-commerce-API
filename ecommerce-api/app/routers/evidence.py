
from typing import List
from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.database import get_sync_db
from app.services.auth_service import get_current_user_optional
from app.services.evidence_service import get_visible_evidence
from app.marketplace.schemas.version import EvidenceResponse

router = APIRouter()

@router.get("/versions/{version_id}", response_model=List[EvidenceResponse], status_code=status.HTTP_200_OK)
def api_get_evidence(
    version_id: int,
    db: Session = Depends(get_sync_db),
    current_user = Depends(get_current_user_optional)
):
    evidence = get_visible_evidence(db, version_id, current_user)

    return evidence