import hashlib
import json
from unittest.mock import MagicMock, patch

from django.test import TestCase, override_settings

from a_core.payments.flouci import generate_flouci_payment, verify_flouci_payment
from a_core.payments.invoice import _sanitize_filename
from a_core.payments.paymee import verify_webhook


class PaymentSecurityTests(TestCase):
    @override_settings(PAYMEE_API_KEY="secret-key-123")
    def test_paymee_verify_webhook_accepts_valid_and_rejects_falsy_strings(self):
        token = "tok_abc"
        valid_paid = hashlib.md5(f"{token}1secret-key-123".encode()).hexdigest()
        valid_unpaid = hashlib.md5(f"{token}0secret-key-123".encode()).hexdigest()

        self.assertTrue(
            verify_webhook({"token": token, "payment_status": True, "check_sum": valid_paid})
        )
        self.assertTrue(
            verify_webhook({"token": token, "payment_status": "0", "check_sum": valid_unpaid})
        )
        # String "0" must NOT be treated as truthy "1"
        self.assertFalse(
            verify_webhook({"token": token, "payment_status": "0", "check_sum": valid_paid})
        )
        self.assertFalse(
            verify_webhook({"token": token, "payment_status": "invalid", "check_sum": valid_paid})
        )

    @override_settings(PAYMEE_API_KEY=None)
    def test_paymee_verify_webhook_fails_when_api_key_missing(self):
        token = "tok_abc"
        forged = hashlib.md5(f"{token}1None".encode()).hexdigest()
        self.assertFalse(
            verify_webhook({"token": token, "payment_status": True, "check_sum": forged})
        )

    @override_settings(FLOUCI_APP_TOKEN="pub_tok", FLOUCI_APP_SECRET="sec_tok")
    @patch("a_core.payments.flouci.urllib_request.urlopen")
    def test_flouci_generate_returns_link_and_payment_id_and_verify_works(self, mock_urlopen):
        mock_resp = MagicMock()
        mock_resp.__enter__.return_value.read.return_value = json.dumps(
            {"result": {"success": True, "link": "https://flouci.com/pay/1", "payment_id": "pid_99"}}
        ).encode()
        mock_urlopen.return_value = mock_resp

        res = generate_flouci_payment(5000, "https://ok", "https://fail")
        self.assertEqual(res, {"link": "https://flouci.com/pay/1", "payment_id": "pid_99"})
        self.assertEqual(mock_urlopen.call_args.kwargs["timeout"], 15)

        verify_resp = MagicMock()
        verify_resp.__enter__.return_value.read.return_value = json.dumps(
            {"result": {"status": "SUCCESS"}}
        ).encode()
        mock_urlopen.return_value = verify_resp

        verified = verify_flouci_payment("pid_99")
        self.assertEqual(verified["result"]["status"], "SUCCESS")

    def test_invoice_sanitize_filename_strips_header_injection(self):
        self.assertEqual(_sanitize_filename('inv"\r\nX-Evil: 1.pdf'), "inv_X-Evil_1.pdf")
        self.assertEqual(_sanitize_filename(".."), "document.pdf")
