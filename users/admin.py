from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from .models import User


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    ordering = ["-created_at"]
    list_display = [
        "phone_number",
        "first_name",
        "last_name",
        "email",
        "wallet_balance",
        "is_active",
        "is_staff",
        "created_at",
    ]
    list_filter = ["is_active", "is_staff", "created_at"]
    search_fields = ["phone_number", "email", "first_name", "last_name"]
    readonly_fields = ["created_at", "updated_at", "last_login"]

    fieldsets = (
        ("Login Credentials", {"fields": ("phone_number", "password")}),
        ("Personal Info", {"fields": ("first_name", "last_name", "email")}),
        ("Permissions & Status", {"fields": ("is_active", "is_staff", "is_superuser", "groups", "user_permissions")}),
        ("Timestamps", {"fields": ("last_login", "created_at", "updated_at")}),
    )

    add_fieldsets = (
        (
            None,
            {
                "classes": ("wide",),
                "fields": ("phone_number", "email", "first_name", "last_name", "password1", "password2", "is_active", "is_staff"),
            },
        ),
    )

    @admin.display(description="Wallet Balance (₦)")
    def wallet_balance(self, obj):
        if hasattr(obj, "wallet"):
            return f"₦{obj.wallet.balance}"
        return "₦0.00"