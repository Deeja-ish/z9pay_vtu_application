from rest_framework import serializers
from .models import Wallet, WalletLedger
from decimal import Decimal
from django.core.validators import MinValueValidator


class WalletSerializer(serializers.ModelSerializer):
    phone_number = serializers.CharField(source="user.phone_number", read_only=True)

    class Meta:
        model = Wallet
        fields = [
            "id",
            "phone_number",
            "balance",
            "bank_name",
            "account_number",
            "account_name",
            "is_locked",
            "updated_at",
        ]


class WalletLedgerSerializer(serializers.ModelSerializer):
    class Meta:
        model = WalletLedger
        fields = [
            "id",
            "reference",
            "transaction_type",
            "source",
            "amount",
            "balance_before",
            "balance_after",
            "description",
            "created_at",
        ]

class WalletFundInitiateSerializer(serializers.Serializer):
    amount = serializers.DecimalField(
        max_digits=12, 
        decimal_places=2, 
        validators=[MinValueValidator(Decimal("100.00"))] # Minimum ₦100 deposit
    )
    callback_url = serializers.URLField(required=False, allow_blank=True)