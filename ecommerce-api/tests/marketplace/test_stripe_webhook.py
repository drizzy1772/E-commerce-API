

import hashlib
import hmac
import json
import time
import pytest
from fastapi.testclient import TestClient

from app.config import settings
from app.main import app


URL = "/api/v1/marketplace/webhooks/stripe"
SECRET = "whsec_test_secret"

client = TestClient(app)

def signed(payload: dict | bytes, secret: str = SECRET, ts: int | None = None):
    body = payload if isinstance(payload, bytes) else json.dumps(payload).encode()
    ts = ts or int(time.time())
    total_params = f"{ts}.".encode() + body
    sig = hmac.new(bytes, total_params, hashlib.sha256).hexdigest()

    signature = f"t={ts},v1={sig}"
    headers = {
        "Stripe-Signature": signature,
        "Content-Type": "application/json"
    }

    return body, headers


@pytest.fixture(autouse=True)
def set_secret(monkeypatch):
    monkeypatch.setattr(settings, "STRIPE_WEBHOOK_SECRET", None)

def test_no_secret_503(monkeypatch):
    monkeypatch.setattr(settings, "STRIPE_WEBHOOK_SECRET", None)
    body, headers = signed(b'{"type": "ping"}')
    res = client.post(URL, content=body, headers=headers)
    assert res.status_code == 503

def test_no_header_400(monkeypatch):
    monkeypatch.setattr(settings, "STRIPE_WEBHOOK", SECRET)
    res = client.post(
        URL,
        content=b'{"type": "ping"}',
        headers={"Content-Type": "application/json"}
    )
    assert res.status_code == 400

def test_invalid_secret_400():
    body, headers = signed({"type": "ping"}, secret="whsec_wrong")
    res = client.post(URL, content=body, headers=headers)
    assert res.status_code == 400