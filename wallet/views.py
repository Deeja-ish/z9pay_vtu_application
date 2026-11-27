from rest_framework import generics, permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView
from django.contrib.auth import get_user_model
from decimal import Decimal

from .models import Wallet, WalletLedger
from .serializers import WalletSerializer, WalletLedgerSerializer, WalletFundInitiateSerializer
from .paystack import PaystackClient
from .services import WalletService
from drf_spectacular.utils import extend_schema
import uuid

User = get_user_model()


class WalletDetailView(generics.RetrieveAPIView):
    """GET /api/v1/wallet/ -> Returns current user's wallet balance and DVA bank details."""
    serializer_class = WalletSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_object(self):
        return self.request.user.wallet


class WalletLedgerListView(generics.ListAPIView):
    """GET /api/v1/wallet/ledger/ -> Returns the user's personal statement (credits/debits)."""
    serializer_class = WalletLedgerSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return WalletLedger.objects.filter(wallet=self.request.user.wallet)

class PaystackWebhookView(APIView):
    """
    Handles incoming webhooks from Paystack:
    1. dedicatedaccount.assign.success -> Saves the new bank account number to the user's Wallet.
    2. charge.success -> Credits the user's Wallet when they transfer money or pay via card.
    """
    permission_classes = [permissions.AllowAny] # Secured via HMAC signature instead of JWT
    @extend_schema(exclude=True)
    def post(self, request, *args, **kwargs):
        signature = request.headers.get("x-paystack-signature", "")
        if not PaystackClient.verify_webhook_signature(request.body, signature):
            return Response({"error": "Invalid signature"}, status=status.HTTP_400_BAD_REQUEST)

        event = request.data.get("event")
        data = request.data.get("data", {})

        # CASE 1: Paystack finished assigning the user's Dedicated Virtual Account
        if event == "dedicatedaccount.assign.success":
            customer_email = data.get("customer", {}).get("email")
            customer_code = data.get("customer", {}).get("customer_code")
            dva = data.get("dedicated_account", {})

            if customer_email and dva:
                Wallet.objects.filter(user__email=customer_email).update(
                    paystack_customer_code=customer_code,
                    bank_name=dva.get("bank", {}).get("name"),
                    account_number=dva.get("account_number"),
                    account_name=dva.get("account_name"),
                )
            return Response({"status": "DVA updated"}, status=status.HTTP_200_OK)

        # CASE 2: A user funded their wallet (via Bank Transfer to DVA or Card Checkout)
        elif event == "charge.success":
            reference = data.get("reference")
            amount_in_kobo = data.get("amount", 0)
            customer_email = data.get("customer", {}).get("email")
            channel = data.get("channel") # "dedicated_nuban" for DVA transfer, "card" for ATM card

            # Convert kobo to Naira accurately using Decimal
            amount_in_naira = Decimal(str(amount_in_kobo)) / Decimal("100")

            user = User.objects.filter(email=customer_email).first()
            if user and amount_in_naira > Decimal("0.00"):
                source = (
                    WalletLedger.SourceType.PAYSTACK_DVA 
                    if channel == "dedicated_nuban" 
                    else WalletLedger.SourceType.PAYSTACK_CARD
                )
                WalletService.credit_wallet(
                    user_id=user.id,
                    amount=amount_in_naira,
                    reference=f"PSK-{reference}",
                    source=source,
                    description=f"Wallet funded via Paystack ({channel})",
                    metadata={"paystack_reference": reference, "channel": channel},
                )

            return Response({"status": "Wallet credited"}, status=status.HTTP_200_OK)

        # Return 200 OK for any other unhandled Paystack events so Paystack stops retrying
        return Response({"status": "Ignored"}, status=status.HTTP_200_OK)

class WalletFundInitiateView(APIView):
    """
    POST /api/v1/wallet/fund/initiate/
    Starts the process of adding money using an ATM card or USSD via Paystack.
    """
    permission_classes = [permissions.IsAuthenticated]
    @extend_schema(
        tags=["Wallet"],
        summary="Initiate Paystack Card/USSD funding",
        request=WalletFundInitiateSerializer,
        responses={
            200: {
                "type": "object",
                "properties": {
                    "authorization_url": {"type": "string"},
                    "access_code": {"type": "string"},
                    "reference": {"type": "string"},
                },
            }
        },
    )

    def post(self, request, *args, **kwargs):
        serializer = WalletFundInitiateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        amount = serializer.validated_data["amount"]
        callback_url = serializer.validated_data.get("callback_url")
        reference = f"FUND_{uuid.uuid4().hex[:12].upper()}"

        try:
            paystack_res = PaystackClient.initialize_transaction(
                email=request.user.email,
                amount_naira=amount,
                reference=reference,
                callback_url=callback_url,
            )
            return Response(paystack_res.get("data", {}), status=status.HTTP_200_OK)
        except Exception as e:
            return Response(
                {"error": f"Unable to initialize card payment: {str(e)}"},
                status=status.HTTP_502_BAD_GATEWAY,
            )