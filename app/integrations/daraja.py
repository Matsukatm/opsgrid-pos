"""Safaricom Daraja: OAuth, STK push and STK status query."""
import base64
from datetime import datetime
from decimal import Decimal
from zoneinfo import ZoneInfo

import httpx

from app.core.app_config import config


class DarajaError(Exception):
    def __init__(self, message: str, ambiguous: bool = False):
        super().__init__(message)
        self.ambiguous = ambiguous


def _post(path: str, body: dict) -> dict:
    cfg = config()
    if not all((cfg.mpesa_consumer_key, cfg.mpesa_consumer_secret, cfg.mpesa_shortcode,
                cfg.mpesa_passkey)):
        raise DarajaError("M-Pesa is not configured")
    try:
        token = httpx.get(f"{cfg.mpesa_base_url}/oauth/v1/generate?grant_type=client_credentials",
                          auth=(cfg.mpesa_consumer_key, cfg.mpesa_consumer_secret), timeout=20)
        token.raise_for_status()
        access = token.json()["access_token"]
    except (httpx.HTTPError, ValueError, KeyError) as exc:
        raise DarajaError("Could not authenticate with M-Pesa") from exc
    stamp = datetime.now(ZoneInfo("Africa/Nairobi")).strftime("%Y%m%d%H%M%S")
    password = base64.b64encode(
        f"{cfg.mpesa_shortcode}{cfg.mpesa_passkey}{stamp}".encode()).decode()
    body = {"BusinessShortCode": cfg.mpesa_shortcode, "Password": password,
            "Timestamp": stamp, **body}
    try:
        response = httpx.post(f"{cfg.mpesa_base_url}{path}", json=body, timeout=30,
                              headers={"Authorization": f"Bearer {access}"})
        data = response.json()
    except (httpx.HTTPError, ValueError) as exc:
        raise DarajaError("No clear response from M-Pesa", ambiguous=True) from exc
    if response.status_code >= 400:
        raise DarajaError(str(data.get("errorMessage", "M-Pesa rejected the request")),
                          ambiguous=response.status_code >= 500)
    return data


def stk_push(phone_e164: str, amount: Decimal, reference: str) -> dict:
    cfg = config()
    if amount != amount.to_integral_value():
        raise DarajaError("M-Pesa amounts must be whole shillings")
    phone = phone_e164.lstrip("+")
    data = _post("/mpesa/stkpush/v1/processrequest", {
        "TransactionType": cfg.mpesa_transaction_type, "Amount": int(amount), "PartyA": phone,
        "PartyB": cfg.mpesa_shortcode, "PhoneNumber": phone,
        "CallBackURL": f"{cfg.mpesa_callback_base_url}/api/v1/mpesa/callback/"
                       f"{cfg.mpesa_callback_token}/stk",
        "AccountReference": reference[:12], "TransactionDesc": "Payment"})
    if str(data.get("ResponseCode")) != "0":
        raise DarajaError(str(data.get("ResponseDescription", "STK push refused")))
    return data


def stk_query(checkout_request_id: str) -> str | None:
    """Result code as text, or None while still unknown."""
    try:
        data = _post("/mpesa/stkpushquery/v1/query", {"CheckoutRequestID": checkout_request_id})
    except DarajaError:
        return None
    code = data.get("ResultCode")
    return None if code is None else str(code)
