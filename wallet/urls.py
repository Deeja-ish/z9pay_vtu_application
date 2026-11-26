from django.urls import path
from .views import (
    WalletDetailView,
    WalletLedgerListView,
    WalletFundInitiateView,
    PaystackWebhookView,
)

urlpatterns = [
    path("", WalletDetailView.as_view(), name="wallet-detail"),
    path("ledger/", WalletLedgerListView.as_view(), name="wallet-ledger"),
    path("fund/initiate/", WalletFundInitiateView.as_view(), name="wallet-fund-initiate"),
    path("webhook/", PaystackWebhookView.as_view(), name="paystack-webhook"),
]