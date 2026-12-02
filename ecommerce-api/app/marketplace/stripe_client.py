


from stripe import StripeClient
from app.config import settings

if settings.STRIPE_SECRET_KEY:
    stripe_client = StripeClient(settings.STRIPE_SECRET_KEY)
else:
    stripe_client = None
