from decimal import Decimal
from django.contrib.auth import get_user_model
from django.test import override_settings
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from catalog.models import Network, DataPlan
from wallet.models import WalletLedger
from wallet.services import WalletService
from .models import DataTransaction

User = get_user_model()


@override_settings(
    Z9PAY_MOCK_MODE=True,
    CELERY_TASK_ALWAYS_EAGER=True,
    PAYSTACK_SECRET_KEY="sk_test_dummy_12345",
)
class DataPurchaseAndReconciliationTests(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            phone_number="08033334444",
            email="buyer@example.com",
            first_name="Zainab",
            last_name="Musa",
            password="StrongPassword123!",
        )
        self.other_user = User.objects.create_user(
            phone_number="08055556666",
            email="other@example.com",
            first_name="Other",
            last_name="User",
            password="StrongPassword123!",
        )

        self.network = Network.objects.create(name="MTN Nigeria", code="MTN", z9pay_network_id="mtn")
        self.plan = DataPlan.objects.create(
            network=self.network,
            name="1GB SME",
            category="SME",
            validity="30 Days",
            z9pay_plan_code="Z9P_MTN_1GB_TEST",
            cost_price=Decimal("250.00"),
            selling_price=Decimal("280.00"),
        )
        self.purchase_url = reverse("purchase-data")
        self.tx_list_url = reverse("transaction-list")

    def test_purchase_fails_when_balance_insufficient(self):
        self.client.force_authenticate(user=self.user)
        res = self.client.post(
            self.purchase_url,
            {"plan_id": str(self.plan.id), "phone_number": "08031234567", "reference": "TX-INSUFF-01"},
            format="json",
        )
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(DataTransaction.objects.count(), 0)

    def test_successful_purchase_and_idempotency(self):
        WalletService.credit_wallet(
            user_id=self.user.id,
            amount=Decimal("1000.00"),
            reference="FUND-01",
            source=WalletLedger.SourceType.ADMIN_ADJUSTMENT,
            description="Test funding",
        )
        self.client.force_authenticate(user=self.user)

        payload = {"plan_id": str(self.plan.id), "phone_number": "08031234567", "reference": "TX-OK-01"}

        # First call succeeds and deducts ₦280.00
        res1 = self.client.post(self.purchase_url, payload, format="json")
        self.assertEqual(res1.status_code, status.HTTP_201_CREATED)
        self.assertEqual(res1.data["status"], "SUCCESS")

        self.user.wallet.refresh_from_db()
        self.assertEqual(self.user.wallet.balance, Decimal("720.00"))

        # Duplicate call with same reference returns 200 OK without charging again
        res2 = self.client.post(self.purchase_url, payload, format="json")
        self.assertEqual(res2.status_code, status.HTTP_200_OK)
        self.user.wallet.refresh_from_db()
        self.assertEqual(self.user.wallet.balance, Decimal("720.00"))

    def test_failed_z9pay_purchase_triggers_automatic_refund(self):
        WalletService.credit_wallet(
            user_id=self.user.id,
            amount=Decimal("1000.00"),
            reference="FUND-02",
            source=WalletLedger.SourceType.ADMIN_ADJUSTMENT,
            description="Test funding",
        )
        self.client.force_authenticate(user=self.user)

        # Numbers ending in 0000 trigger simulated Z9Pay failure in Mock Mode
        res = self.client.post(
            self.purchase_url,
            {"plan_id": str(self.plan.id), "phone_number": "08031230000", "reference": "TX-FAIL-01"},
            format="json",
        )
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        self.assertEqual(res.data["status"], "REFUNDED")

        # Balance must be restored to ₦1,000.00
        self.user.wallet.refresh_from_db()
        self.assertEqual(self.user.wallet.balance, Decimal("1000.00"))

        # User isolation check: other_user cannot inspect this transaction
        self.client.force_authenticate(user=self.other_user)
        detail_url = reverse("transaction-detail", kwargs={"reference": "TX-FAIL-01"})
        other_res = self.client.get(detail_url)
        self.assertEqual(other_res.status_code, status.HTTP_404_NOT_FOUND)