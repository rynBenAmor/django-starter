# https://www.paymee.tn/paymee-integration-with-redirection/
# https://www.paymee.tn/swagger.html
import hashlib
import hmac
import json
from urllib import error as urllib_error
from urllib import request as urllib_request

from django.conf import settings

PAYMEE_SANDBOX_URL = "https://sandbox.paymee.tn/api/v2/payments/create"
PAYMEE_LIVE_URL = "https://app.paymee.tn/api/v2/payments/create"
DEFAULT_TIMEOUT = 15


def _get_api_url() -> str:
    return PAYMEE_LIVE_URL if not settings.DEBUG else PAYMEE_SANDBOX_URL


def _get_api_key() -> str:
    api_key = getattr(settings, "PAYMEE_API_KEY", None)
    if not api_key:
        raise ValueError("PAYMEE_API_KEY must be configured in settings.")
    return api_key


def generate_paymee_payment(
    amount,
    note,
    first_name,
    last_name,
    email,
    phone,
    return_url,
    cancel_url,
    webhook_url,
    order_id=None,
    request_timeout=DEFAULT_TIMEOUT,
) -> str:
    """
    Initiates a payment session using the Paymee Payments API and returns the hosted payment URL.
    """
    api_key = _get_api_key()

    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Token {api_key}",
    }
    payload = {
        "amount": amount,
        "note": note,
        "first_name": first_name,
        "last_name": last_name,
        "email": email,
        "phone": phone,
        "return_url": return_url,
        "cancel_url": cancel_url,
        "webhook_url": webhook_url,
    }
    if order_id:
        payload["order_id"] = order_id

    req = urllib_request.Request(
        _get_api_url(),
        data=json.dumps(payload).encode("utf-8"),
        headers=headers,
        method="POST",
    )

    try:
        with urllib_request.urlopen(req, timeout=request_timeout) as resp:
            raw_body = resp.read().decode("utf-8")
    except urllib_error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        raise ValueError(f"Paymee HTTP {exc.code}: {body}") from exc
    except urllib_error.URLError as exc:
        raise ValueError(f"Paymee connection error: {exc.reason}") from exc

    try:
        data = json.loads(raw_body)
    except json.JSONDecodeError as exc:
        raise ValueError(f"Invalid JSON from Paymee: {exc}") from exc

    if data.get("status") and data.get("data", {}).get("payment_url"):
        return data["data"]["payment_url"]
    raise ValueError(f"Paymee initiation error: {data}")


def _normalize_payment_status(raw_status) -> str | None:
    if isinstance(raw_status, bool):
        return "1" if raw_status else "0"
    if isinstance(raw_status, int) and raw_status in (0, 1):
        return str(raw_status)
    if isinstance(raw_status, str):
        lowered = raw_status.strip().lower()
        if lowered in ("1", "true"):
            return "1"
        if lowered in ("0", "false"):
            return "0"
    return None


def verify_webhook(payload: dict) -> bool:
    """
    Verifies Paymee webhook payload integrity using ``check_sum``.
    ``check_sum = md5(token + payment_status_int + API_KEY)``
    """
    if not isinstance(payload, dict):
        return False

    api_key = getattr(settings, "PAYMEE_API_KEY", None)
    token = payload.get("token")
    provided = payload.get("check_sum")
    status_int = _normalize_payment_status(payload.get("payment_status"))

    if not api_key or not token or not provided or status_int is None:
        return False

    expected = hashlib.md5(f"{token}{status_int}{api_key}".encode("utf-8")).hexdigest()
    return hmac.compare_digest(expected, str(provided).strip().lower())
