# https://flouci.stoplight.io/docs/flouci-payment-apis/455b330c10e0d-en-flouci-payment-api
import json
from urllib import error as urllib_error
from urllib import request as urllib_request

from django.conf import settings

FLOUCI_GENERATE_URL = "https://developers.flouci.com/api/generate_payment"
FLOUCI_VERIFY_URL = "https://developers.flouci.com/api/verify_payment/{payment_id}"
DEFAULT_TIMEOUT = 15


def _get_flouci_credentials() -> tuple[str, str]:
    app_token = getattr(settings, "FLOUCI_APP_TOKEN", None)
    app_secret = getattr(settings, "FLOUCI_APP_SECRET", None)
    if not app_token or not app_secret:
        raise ValueError("FLOUCI_APP_TOKEN and FLOUCI_APP_SECRET must be configured in settings.")
    return app_token, app_secret


def generate_flouci_payment(
    amount,
    success_link,
    fail_link,
    tracking_id=None,
    accept_card=True,
    timeout_secs=1200,
    request_timeout=DEFAULT_TIMEOUT,
) -> dict[str, str]:
    """
    Initiates a payment session using the Flouci Payments API.

    Returns:
        dict: ``{"link": <hosted_payment_url>, "payment_id": <flouci_payment_id>}``.
              Persist ``payment_id`` and always verify it server-side with
              ``verify_flouci_payment(payment_id)`` before fulfilling an order.
    """
    app_token, app_secret = _get_flouci_credentials()

    payload = {
        "app_token": app_token,
        "app_secret": app_secret,
        "accept_card": str(accept_card).lower(),
        "amount": str(amount),
        "success_link": success_link,
        "fail_link": fail_link,
        "session_timeout_secs": timeout_secs,
        "developer_tracking_id": tracking_id or "",
    }

    req = urllib_request.Request(
        FLOUCI_GENERATE_URL,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )

    try:
        with urllib_request.urlopen(req, timeout=request_timeout) as resp:
            raw_body = resp.read().decode("utf-8")
    except urllib_error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        raise ValueError(f"Flouci HTTP {exc.code}: {body}") from exc
    except urllib_error.URLError as exc:
        raise ValueError(f"Flouci connection error: {exc.reason}") from exc

    try:
        data = json.loads(raw_body)
        result = data.get("result") or {}
        if result.get("success") and result.get("link"):
            return {
                "link": result["link"],
                "payment_id": result.get("payment_id", ""),
            }
        raise ValueError(f"Payment creation failed: {data}")
    except (KeyError, json.JSONDecodeError) as exc:
        raise ValueError(f"Invalid response from Flouci: {exc}\nRaw response: {raw_body}") from exc


def verify_flouci_payment(payment_id: str, request_timeout=DEFAULT_TIMEOUT) -> dict:
    """
    Verify a Flouci payment server-side before marking an order as paid.

    Never trust the ``success_link`` browser redirect alone; always call this
    endpoint with the ``payment_id`` returned during initiation.
    """
    if not payment_id:
        raise ValueError("payment_id is required.")
    app_token, app_secret = _get_flouci_credentials()

    url = FLOUCI_VERIFY_URL.format(payment_id=payment_id)
    req = urllib_request.Request(
        url,
        headers={
            "Content-Type": "application/json",
            "apppublic": app_token,
            "appsecret": app_secret,
        },
        method="GET",
    )

    try:
        with urllib_request.urlopen(req, timeout=request_timeout) as resp:
            raw_body = resp.read().decode("utf-8")
    except urllib_error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        raise ValueError(f"Flouci verify HTTP {exc.code}: {body}") from exc
    except urllib_error.URLError as exc:
        raise ValueError(f"Flouci verify connection error: {exc.reason}") from exc

    try:
        return json.loads(raw_body)
    except json.JSONDecodeError as exc:
        raise ValueError(f"Invalid JSON from Flouci verify: {exc}") from exc
