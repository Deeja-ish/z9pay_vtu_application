import uuid
from decimal import Decimal
from django.core.validators import MinValueValidator
from django.db import models


class Network(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=100, help_text="e.g., Airtel, MTN")
    # Standardized grouping code for frontend filtering (?network=MTN)
    code = models.CharField(max_length=20, db_index=True, help_text="e.g., MTN, AIRTEL, GLO, 9MOBILE")

    # Unique upstream Z9Pay identifiers from GET /data/networks/
    z9pay_network_id = models.CharField(
        max_length=50,
        unique=True,
        db_index=True,
        help_text="Numeric 'id' from Z9Pay /data/networks/ (used to fetch /data/networks/{id}/plans/).",
    )
    z9pay_service_id = models.CharField(
        max_length=100,
        blank=True,
        null=True,
        help_text="'service_id' UUID/code returned by Z9Pay.",
    )

    is_active = models.BooleanField(default=True, help_text="Uncheck to temporarily hide this network from users.")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name", "z9pay_network_id"]

    def __str__(self):
        status = "Active" if self.is_active else "Offline"
        return f"{self.name} [ID: {self.z9pay_network_id}] ({status})"


class DataPlan(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    network = models.ForeignKey(Network, on_delete=models.CASCADE, related_name="plans")

    name = models.CharField(max_length=150, help_text="e.g., 110MB Plan (1 Day)")
    category = models.CharField(max_length=50, default="general", db_index=True, help_text="Maps to Z9Pay 'plan_type'.")
    validity = models.CharField(max_length=50, default="30 Days", help_text="Extracted from plan name, e.g., 1 Day, 30 Days.")

    # Upstream mapping to Z9Pay
    z9pay_plan_id = models.PositiveIntegerField(blank=True, null=True, help_text="Numeric 'id' from Z9Pay plans endpoint.")
    z9pay_plan_code = models.CharField(
        max_length=100,
        unique=True,
        db_index=True,
        help_text="'variation_id' from Z9Pay (e.g., KUD-DAT-AIRT-060).",
    )

    # Pricing & Profit Margin
    cost_price = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.00"))],
        help_text="'api_seller_price' charged to us by Z9Pay.",
    )
    selling_price = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.00"))],
        help_text="Custom retail price shown to our users.",
    )

    is_active = models.BooleanField(default=True, help_text="Uncheck to hide this specific plan from users.")
    sort_order = models.PositiveIntegerField(default=0, help_text="Controls display order in the app.")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["sort_order", "selling_price"]

    @property
    def profit_margin(self) -> Decimal:
        return self.selling_price - self.cost_price

    def __str__(self):
        return f"{self.network.name} - {self.name} (₦{self.selling_price})"