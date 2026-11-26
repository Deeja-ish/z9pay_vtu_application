import uuid
from django import forms
from django.contrib import admin, messages
from django.core.exceptions import ValidationError
from .models import Wallet, WalletLedger
from .services import WalletService, InsufficientBalanceError


@admin.register(Wallet)
class WalletAdmin(admin.ModelAdmin):
    list_display = [
        "user",
        "balance",
        "bank_name",
        "account_number",
        "is_locked",
        "updated_at",
    ]
    list_filter = ["is_locked", "bank_name"]
    list_editable = ["is_locked"]  # Boss can freeze/unfreeze a suspicious wallet with 1 click!
    search_fields = ["user__phone_number", "user__email", "account_number"]
    # Balance is strictly read-only here so the admin MUST use the Ledger to add/remove money with a reason!
    readonly_fields = ["user", "balance", "paystack_customer_code", "created_at", "updated_at"]


class ManualLedgerAdjustmentForm(forms.ModelForm):
    class Meta:
        model = WalletLedger
        fields = ["wallet", "transaction_type", "amount", "description"]

    def clean_description(self):
        desc = self.cleaned_data.get("description", "").strip()
        if len(desc) < 5:
            raise ValidationError("You must provide a clear reason (at least 5 characters) for this manual wallet adjustment.")
        return desc


@admin.register(WalletLedger)
class WalletLedgerAdmin(admin.ModelAdmin):
    form = ManualLedgerAdjustmentForm
    list_display = [
        "reference",
        "wallet",
        "transaction_type",
        "source",
        "amount",
        "balance_before",
        "balance_after",
        "description",
        "created_at",
    ]
    list_filter = ["transaction_type", "source", "created_at"]
    search_fields = ["reference", "wallet__user__phone_number", "wallet__user__email", "description"]

    def get_readonly_fields(self, request, obj=None):
        # Existing ledger records are 100% immutable (cannot be edited after creation)
        if obj:
            return [f.name for f in self.model._meta.fields]
        return []

    def has_delete_permission(self, request, obj=None):
        # Prevent anyone from deleting financial audit logs
        return False

    def save_model(self, request, obj, form, change):
        """
        When the Boss creates a manual ledger entry in the Admin panel,
        route it through WalletService so the user's Wallet balance updates atomically!
        """
        if change:
            return

        ref = f"ADMIN_{uuid.uuid4().hex[:10].upper()}"
        reason = f"{obj.description} (By Admin: {request.user.phone_number})"

        try:
            if obj.transaction_type == WalletLedger.TransactionType.CREDIT:
                WalletService.credit_wallet(
                    user_id=obj.wallet.user_id,
                    amount=obj.amount,
                    reference=ref,
                    source=WalletLedger.SourceType.ADMIN_ADJUSTMENT,
                    description=reason,
                )
            else:
                WalletService.debit_wallet(
                    user_id=obj.wallet.user_id,
                    amount=obj.amount,
                    reference=ref,
                    source=WalletLedger.SourceType.ADMIN_ADJUSTMENT,
                    description=reason,
                )
        except InsufficientBalanceError as e:
            messages.error(request, f"Failed to debit wallet: {e}")