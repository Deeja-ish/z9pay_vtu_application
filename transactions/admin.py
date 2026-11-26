from decimal import Decimal
from django.contrib import admin, messages
from django.db import transaction
from django.db.models import Sum, F
from wallet.models import WalletLedger
from wallet.services import WalletService
from .models import DataTransaction
from .tasks import verify_pending_z9pay_transaction


@admin.register(DataTransaction)
class DataTransactionAdmin(admin.ModelAdmin):
    list_display = [
        "reference",
        "user",
        "phone_number",
        "plan",
        "amount_charged",
        "cost_price",
        "display_profit",
        "status",
        "created_at",
    ]
    list_filter = ["status", "plan__network", "created_at"]
    search_fields = ["reference", "z9pay_reference", "phone_number", "user__phone_number"]
    readonly_fields = [
        "id",
        "user",
        "plan",
        "phone_number",
        "reference",
        "z9pay_reference",
        "amount_charged",
        "cost_price",
        "z9pay_raw_response",
        "created_at",
        "updated_at",
    ]
    actions = ["action_manual_refund", "action_reverify_with_z9pay"]

    @admin.display(description="Profit (₦)")
    def display_profit(self, obj):
        return f"₦{obj.profit}"

    @admin.action(description="Refund selected PENDING/FAILED transactions to user wallet")
    def action_manual_refund(self, request, queryset):
        refunded_count = 0
        for tx in queryset:
            with transaction.atomic():
                locked_tx = DataTransaction.objects.select_for_update().get(id=tx.id)
                if locked_tx.status in [DataTransaction.Status.PENDING, DataTransaction.Status.FAILED]:
                    locked_tx.status = DataTransaction.Status.REFUNDED
                    locked_tx.response_message = f"Manually refunded by Admin ({request.user.phone_number})"
                    locked_tx.save()

                    WalletService.credit_wallet(
                        user_id=locked_tx.user_id,
                        amount=locked_tx.amount_charged,
                        reference=f"REFUND-{locked_tx.reference}",
                        source=WalletLedger.SourceType.PURCHASE_REFUND,
                        description=f"Admin manual refund for transaction {locked_tx.reference}",
                        metadata={"original_reference": locked_tx.reference, "admin": request.user.phone_number},
                    )
                    refunded_count += 1

        self.message_user(
            request,
            f"Successfully refunded {refunded_count} transaction(s) back to customer wallets.",
            messages.SUCCESS,
        )

    @admin.action(description="Re-query Z9Pay (/verify/) for selected PENDING transactions")
    def action_reverify_with_z9pay(self, request, queryset):
        pending_txs = queryset.filter(status=DataTransaction.Status.PENDING)
        count = pending_txs.count()
        for tx in pending_txs:
            verify_pending_z9pay_transaction.delay(str(tx.id))
        self.message_user(
            request,
            f"Triggered Z9Pay status verification for {count} pending transaction(s).",
            messages.INFO,
        )

    def changelist_view(self, request, extra_context=None):
        """
        Displays a live Sales & Profit summary banner at the top of the Transactions Admin page!
        """
        response = super().changelist_view(request, extra_context=extra_context)
        try:
            qs = response.context_data["cl"].queryset.filter(status=DataTransaction.Status.SUCCESS)
            metrics = qs.aggregate(
                total_sales=Sum("amount_charged"),
                total_cost=Sum("cost_price"),
                total_profit=Sum(F("amount_charged") - F("cost_price")),
            )
            sales = metrics["total_sales"] or Decimal("0.00")
            cost = metrics["total_cost"] or Decimal("0.00")
            profit = metrics["total_profit"] or Decimal("0.00")

            self.message_user(
                request,
                f"📊 SALES REPORT (Successful Orders) — Total Sales: ₦{sales:,.2f} | Z9Pay Cost: ₦{cost:,.2f} | Net Profit: ₦{profit:,.2f}",
                messages.INFO,
            )
        except (AttributeError, KeyError):
            pass
        return response