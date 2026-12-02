





from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session
from app.database import get_sync_db

from sqlalchemy.orm import Session

from app.dependencies.idempotency import get_current_user
from app.database import get_sync_db
from app.marketplace.services.buyer_service import get_purchased_prompt

from fastapi import APIRouter, HTTPException

router = APIRouter(prefix="/buyer", tags=["buyer"])

@router.get("/orders/{order_id}/prompt", status_code=status.HTTP_200_OK)
def api_get_prompt(
    order_id: int,
    buyer_id = Depends(get_current_user),
    db: Session = Depends(get_sync_db),
):
    try:
        service = get_purchased_prompt(db, buyer_id.id, order_id)
    except ValueError as e:
        if str(e) == "Invalid order status":
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail=str(e)
                )
        else:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=str(e)
            )

    return service