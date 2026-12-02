from django.contrib import admin, messages
from django.urls import path
from django.shortcuts import redirect
from .models import Network, DataPlan
from .tasks import sync_catalog_from_z9pay


@admin.register(Network)
class NetworkAdmin(admin.ModelAdmin):
    list_display = ["name", "code", "z9pay_network_id", "is_active", "updated_at"]
    list_editable = ["is_active"]
    readonly_fields = ["name", "code", "z9pay_network_id", "created_at", "updated_at"]

    def has_add_permission(self, request):
        # Prevent manual network creation; all networks come from Z9Pay API
        return False


@admin.register(DataPlan)
class DataPlanAdmin(admin.ModelAdmin):
    list_display = [
        "name",
        "network",
        "category",
        "validity",
        "z9pay_plan_code",
        "cost_price",
        "selling_price",
        "display_profit",
        "is_active",
    ]
    list_filter = ["network", "category", "is_active"]
    list_editable = ["selling_price", "is_active"]
    readonly_fields = ["network", "name", "z9pay_plan_code", "cost_price", "created_at", "updated_at"]
    search_fields = ["name", "z9pay_plan_code"]
    actions = ["sync_now_from_z9pay", "apply_20_naira_markup", "apply_50_naira_markup"]

    def has_add_permission(self, request):
        # Prevent manual plan creation; all plans come from Z9Pay API
        return False

    @admin.display(description="Profit Margin (₦)")
    def display_profit(self, obj):
        return f"₦{obj.profit_margin}"

    @admin.action(description="🔄 Sync all networks & plans from Z9Pay API now")
    def sync_now_from_z9pay(self, request, queryset):
        try:
            sync_catalog_from_z9pay()
            self.message_user(request, "Successfully synced networks and plans from Z9Pay!", messages.SUCCESS)
        except Exception as e:
            self.message_user(request, f"Z9Pay sync failed: {str(e)}", messages.ERROR)

    @admin.action(description="💰 Set selling price = Z9Pay cost + ₦20 markup (selected plans)")
    def apply_20_naira_markup(self, request, queryset):
        from decimal import Decimal
        for plan in queryset:
            plan.selling_price = plan.cost_price + Decimal("20.00")
            plan.save(update_fields=["selling_price", "updated_at"])
        self.message_user(request, f"Updated {queryset.count()} plan(s) with a ₦20 profit margin.", messages.SUCCESS)

    @admin.action(description="💰 Set selling price = Z9Pay cost + ₦50 markup (selected plans)")
    def apply_50_naira_markup(self, request, queryset):
        from decimal import Decimal
        for plan in queryset:
            plan.selling_price = plan.cost_price + Decimal("50.00")
            plan.save(update_fields=["selling_price", "updated_at"])
        self.message_user(request, f"Updated {queryset.count()} plan(s) with a ₦50 profit margin.", messages.SUCCESS)