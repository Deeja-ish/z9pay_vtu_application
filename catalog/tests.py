from decimal import Decimal
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from .models import Network, DataPlan


class CatalogTests(APITestCase):
    def setUp(self):
        self.mtn = Network.objects.create(name="MTN Nigeria", code="MTN", z9pay_network_id="mtn", is_active=True)
        self.glo = Network.objects.create(name="Globacom", code="GLO", z9pay_network_id="glo", is_active=False)

        self.mtn_plan = DataPlan.objects.create(
            network=self.mtn,
            name="1GB SME",
            category="SME",
            validity="30 Days",
            z9pay_plan_code="Z9P_MTN_1GB",
            cost_price=Decimal("250.00"),
            selling_price=Decimal("280.00"),
            is_active=True,
        )
        self.glo_plan = DataPlan.objects.create(
            network=self.glo,
            name="1GB Glo",
            category="DIRECT",
            validity="30 Days",
            z9pay_plan_code="Z9P_GLO_1GB",
            cost_price=Decimal("240.00"),
            selling_price=Decimal("270.00"),
            is_active=True,
        )

    def test_networks_list_only_returns_active_networks(self):
        res = self.client.get(reverse("catalog-networks"))
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(len(res.data), 1)
        self.assertEqual(res.data[0]["code"], "MTN")

    def test_plans_hide_cost_price_and_respect_network_circuit_breaker(self):
        res = self.client.get(reverse("catalog-plans"))
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        # Glo is inactive, so only MTN's plan should be returned
        self.assertEqual(len(res.data), 1)
        plan_json = res.data[0]
        self.assertEqual(plan_json["price"], "280.00")
        self.assertNotIn("cost_price", plan_json)
        self.assertNotIn("z9pay_plan_code", plan_json)