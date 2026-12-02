"""
URL configuration for config project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/6.1/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.contrib import admin
from django.http import JsonResponse
from django.urls import path, include
from drf_spectacular.views import (
    SpectacularAPIView,
    SpectacularSwaggerView,
    SpectacularRedocView,
)
from transactions.views import PurchaseDataView


def health_check(request):
    return JsonResponse({
        "status": "online",
        "service": "Z9Pay VTU Backend API",
        "version": "v1",
        "endpoints": {
            "health": "/",
            "admin": "/admin/",
            "docs": {
                "swagger": "/api/docs/",
                "redoc": "/api/redoc/",
                "schema": "/api/schema/",
            },
            "auth": {
                "register": "/api/v1/auth/register/",
                "login": "/api/v1/auth/login/",
                "refresh": "/api/v1/auth/token/refresh/",
                "change_password": "/api/v1/auth/password/change/",
                "forgot_password": "/api/v1/auth/password/forgot/",
                "reset_password": "/api/v1/auth/password/reset/",
            },
            "wallet": {
                "balance": "/api/v1/wallet/",
                "ledger": "/api/v1/wallet/ledger/",
                "fund_initiate": "/api/v1/wallet/fund/initiate/",
                "webhook": "/api/v1/wallet/webhook/",
            },
            "catalog": {
                "networks": "/api/v1/catalog/networks/",
                "plans": "/api/v1/catalog/plans/",
            },
            "purchase": {
                "buy_data": "/api/v1/purchase/data/",
            },
            "transactions": {
                "history": "/api/v1/transactions/",
                "detail": "/api/v1/transactions/<reference>/",
            },
        },
    })


urlpatterns = [
    path("", health_check, name="health-check"),
    path("admin/", admin.site.urls),
    # OpenAPI Schema & Interactive Documentation
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path("api/docs/", SpectacularSwaggerView.as_view(url_name="schema"), name="swagger-ui"),
    path("api/redoc/", SpectacularRedocView.as_view(url_name="schema"), name="redoc"),
    # Application Endpoints
    path("api/v1/auth/", include("users.urls")),
    path("api/v1/wallet/", include("wallet.urls")),
    path("api/v1/catalog/", include("catalog.urls")),
    path("api/v1/purchase/data/", PurchaseDataView.as_view(), name="purchase-data"),
    path("api/v1/transactions/", include("transactions.urls")),
]