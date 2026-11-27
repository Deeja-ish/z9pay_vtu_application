import hmac
import hashlib
import json
from decimal import Decimal
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import override_settings
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from .models import WalletLedger
from .services import WalletService, InsufficientBalanceError

User = get_user_model()
TEST_PAYSTACK_SECRET = "sk_test_dummy_12345"


@override_settings(PAYSTACK_SECRET_KEY=TEST_PAYSTACK_SECRET)
class WalletAndPaystackTests(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            phone_number="08022223333",
            email="walletuser@example.com",
            first_name="Amina",
            last_name="Bello",
            password="StrongPassword123!",
        )
        self.wallet_url = reverse("wallet-detail")
        self.ledger_url = reverse("wallet-ledger")
        self.fund_init_url = reverse("wallet-fund-initiate")
        self.webhook_url = reverse("paystack-webhook")

    def _sign_payload(self, payload_dict: dict):
        raw_bytes = json.dumps(payload_dict).encode("utf-8")
        sig = hmac.new(TEST_PAYSTACK_SECRET.encode("utf-8"), raw_bytes, hashlib.sha512).hexdigest()
        return raw_bytes, sig

    def test_webhook_rejects_invalid_signature(self):
        payload = {"event": "charge.success", "data": {}}
        res = self.client.post(
            self.webhook_url,
            data=json.dumps(payload),
            content_type="application/json",
            HTTP_X_PAYSTACK_SIGNATURE="fake_invalid_signature",
        )
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)

    def test_webhook_dva_assignment_updates_wallet(self):
        payload = {
            "event": "dedicatedaccount.assign.success",
            "data": {
                "customer": {"email": "walletuser@example.com", "customer_code": "CUS_test01"},
                "dedicated_account": {
                    "bank": {"name": "Wema Bank"},
                    "account_number": "9988776655",
                    "account_name": "Z9PAY/AMINA BELLO",
                },
            },
        }
        raw_bytes, sig = self._sign_payload(payload)
        res = self.client.post(
            self.webhook_url,
            data=raw_bytes,
            content_type="application/json",
            HTTP_X_PAYSTACK_SIGNATURE=sig,
        )
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.user.wallet.refresh_from_db()
        self.assertEqual(self.user.wallet.account_number, "9988776655")
        self.assertEqual(self.user.wallet.bank_name, "Wema Bank")

    def test_webhook_deposit_is_idempotent(self):
        payload = {
            "event": "charge.success",
            "data": {
                "reference": "psk_unique_tx_100",
                "amount": 350000,  # ₦3,500.00 in kobo
                "channel": "dedicated_nuban",
                "customer": {"email": "walletuser@example.com"},
            },
        }
        raw_bytes, sig = self._sign_payload(payload)

        # Send webhook twice
        res1 = self.client.post(self.webhook_url, data=raw_bytes, content_type="application/json", HTTP_X_PAYSTACK_SIGNATURE=sig)
        res2 = self.client.post(self.webhook_url, data=raw_bytes, content_type="application/json", HTTP_X_PAYSTACK_SIGNATURE=sig)

        self.assertEqual(res1.status_code, status.HTTP_200_OK)
        self.assertEqual(res2.status_code, status.HTTP_200_OK)

        self.user.wallet.refresh_from_db()
        # Credited ONLY ONCE despite two webhook deliveries
        self.assertEqual(self.user.wallet.balance, Decimal("3500.00"))
        self.assertEqual(WalletLedger.objects.filter(wallet=self.user.wallet).count(), 1)

    def test_debit_insufficient_balance_and_locked_wallet(self):
        with self.assertRaises(InsufficientBalanceError):
            WalletService.debit_wallet(
                user_id=self.user.id,
                amount=Decimal("500.00"),
                reference="TEST-DEBIT-1",
                source=WalletLedger.SourceType.DATA_PURCHASE,
                description="Should fail due to 0 balance",
            )

        WalletService.credit_wallet(
            user_id=self.user.id,
            amount=Decimal("1000.00"),
            reference="TEST-CREDIT-1",
            source=WalletLedger.SourceType.ADMIN_ADJUSTMENT,
            description="Initial credit",
        )
        self.user.wallet.is_locked = True
        self.user.wallet.save()

        with self.assertRaises(ValidationError):
            WalletService.debit_wallet(
                user_id=self.user.id,
                amount=Decimal("200.00"),
                reference="TEST-DEBIT-2",
                source=WalletLedger.SourceType.DATA_PURCHASE,
                description="Should fail because wallet is locked",
            )

    def test_initiate_card_funding_endpoint(self):
        self.client.force_authenticate(user=self.user)
        res = self.client.post(self.fund_init_url, {"amount": "1500.00"}, format="json")
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertIn("authorization_url", res.data)