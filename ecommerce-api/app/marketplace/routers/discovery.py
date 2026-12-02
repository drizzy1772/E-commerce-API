



from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session
from app.database import get_sync_db
from app.marketplace.services.discovery_service import get_active_listings



router = APIRouter(prefix="/discovery", tags=["Discovery"])

@router.get("/listings", status_code=status.HTTP_200_OK)

def api_get_active_listings(
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_sync_db)
):
    service = get_active_listings(db, limit, offset)

    return service