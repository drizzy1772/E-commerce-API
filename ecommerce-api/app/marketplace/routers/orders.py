from app.marketplace.services.buyer_service import (
    create_checkout_session,
    get_purchased_prompt,
)
from app.marketplace.schemas.order import CreateOrderResponse

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.services.auth_service import get_current_user
from app.database import get_sync_db

from app.marketplace.exceptions import (
    PromptVersionNotFoundError,
    ListingInactiveError,
    SelfPurchaseNotAllowedError,
    ActiveOrderExistsError,
    OrderNotFoundError,
    InvalidOrderStatusError,
)


router = APIRouter(prefix="/orders", tags=["Orders"])


@router.post(
    "/{version_id}",
    response_model=CreateOrderResponse,
    status_code=status.HTTP_201_CREATED,
)
def api_create_order(
    version_id: int,
    db: Session = Depends(get_sync_db),
    current_user=Depends(get_current_user),
):
    try:
        order = create_checkout_session(db, current_user.id, version_id)
    except PromptVersionNotFoundError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
    except ListingInactiveError as e:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(e))
    except SelfPurchaseNotAllowedError as e:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(e))
    except ActiveOrderExistsError as e:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(e))

    return order


@router.get("/{order_id}/prompt", status_code=status.HTTP_200_OK)
def api_get_purchased_prompt(
    order_id: int,
    db: Session = Depends(get_sync_db),
    current_user=Depends(get_current_user),
):
    try:
        text = get_purchased_prompt(db, current_user.id, order_id)
    except OrderNotFoundError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
    except InvalidOrderStatusError as e:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(e))

    return {"prompt_text": text}
