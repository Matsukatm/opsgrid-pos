"""SMS providers. SendError.ambiguous means the message may already have been sent."""
import httpx

from app.core.app_config import config


class SendError(Exception):
    def __init__(self, code: str, message: str, ambiguous: bool = False, permanent: bool = False):
        super().__init__(message)
        self.code, self.ambiguous, self.permanent = code, ambiguous, permanent


def send(recipient: str, message: str) -> tuple[str, str]:
    """Return (provider_name, provider_message_id)."""
    cfg = config()
    if cfg.sms_provider != "africastalking":
        raise SendError("NOT_CONFIGURED", "No SMS provider is configured")
    data = {"username": cfg.at_username, "to": recipient, "message": message}
    if cfg.at_sender_id:
        data["from"] = cfg.at_sender_id
    try:
        response = httpx.post(f"{cfg.at_base_url}/version1/messaging", data=data, timeout=20,
                              headers={"apiKey": cfg.at_api_key, "Accept": "application/json"})
    except (httpx.ConnectError, httpx.ConnectTimeout, httpx.PoolTimeout) as exc:
        raise SendError("CONNECT", str(exc)) from exc
    except httpx.HTTPError as exc:
        raise SendError("TRANSPORT", str(exc), ambiguous=True) from exc
    if response.status_code >= 500:
        raise SendError(f"HTTP_{response.status_code}", "Provider error", ambiguous=True)
    if response.status_code >= 400:
        raise SendError(f"HTTP_{response.status_code}", response.text[:200])
    try:
        entry = response.json()["SMSMessageData"]["Recipients"][0]
        code = int(entry["statusCode"])
    except (ValueError, KeyError, IndexError, TypeError) as exc:
        raise SendError("BAD_RESPONSE", "Unreadable provider response", ambiguous=True) from exc
    if code not in (100, 101, 102):
        raise SendError(f"AT_{code}", str(entry.get("status")), permanent=code in (403, 404, 406))
    return "africastalking", str(entry["messageId"])
