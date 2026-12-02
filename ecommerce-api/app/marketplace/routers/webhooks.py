



from typing import Annotated
import stripe
from fastapi import APIRouter, Header, HTTPException, Request
from app.config import settings


router = APIRouter(prefix="/webhooks", tags=["Webhooks"])


@router.post("/stripe", status_code=200)
async def handle(
    request: Request,
    stripe_signature: Annotated[str | None, Header(alias="Stripe-Signature")] = None
):
    if not settings.STRIPE_WEBHOOK_SECRET:
        raise HTTPException(status_code=503, detail="Webhook secret not configured")

    if not stripe_signature:
        raise HTTPException(status_code=400, detail="Missing signature")
    
    payload = await request.body()

    try:
        event = stripe.Webhook.construct_event(
            payload, stripe_signature, settings.STRIPE_WEBHOOK_SECRET
        )
    except (ValueError, stripe.SignatureVerificationError):
        raise HTTPException(status_code=400, detail="Invalid payload")

    return {"received": True}