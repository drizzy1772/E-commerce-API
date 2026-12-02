

from pydantic import BaseModel, Field
from decimal import Decimal

class CreateListingRequest(BaseModel):
    title: str = Field(
        max_length=255
    )
    public_description: str
    price: Decimal = Field(
        ge=Decimal("0.05"),
        decimal_places=2
    )

    initial_prompt_text: str