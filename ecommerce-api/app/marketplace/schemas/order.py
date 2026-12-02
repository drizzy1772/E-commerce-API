




from pydantic import BaseModel
from decimal import Decimal
from app.marketplace.enums import PromptOrderStatus


class CreateOrderResponse(BaseModel):
    order_id: int
    amount: Decimal
    status: PromptOrderStatus
    message: str
    checkout_url: str
