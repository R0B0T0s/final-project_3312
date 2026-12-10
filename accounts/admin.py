from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import AccountReport, InviteCode, Notice, User


@admin.register(User)
class CustomUserAdmin(UserAdmin):
    list_display = ("username", "email", "role", "suspended_until", "is_staff")
    list_filter = ("role", "is_staff", "is_superuser")
    fieldsets = UserAdmin.fieldsets + (("Campus role", {"fields": ("role", "suspended_until")}),)
    add_fieldsets = UserAdmin.add_fieldsets + (("Campus role", {"fields": ("email", "role")}),)


@admin.register(InviteCode)
class InviteCodeAdmin(admin.ModelAdmin):
    """Click "Add invite code" then Save to generate a fresh random code."""

    list_display = ("code", "created_by", "created_at", "used_by", "used_at")
    list_filter = (("used_by", admin.EmptyFieldListFilter),)
    search_fields = ("code", "used_by__username", "used_by__email")
    readonly_fields = ("code", "created_by", "created_at", "used_by", "used_at")
    ordering = ("-created_at",)

    def save_model(self, request, obj, form, change):
        if not change:
            obj.created_by = request.user
        super().save_model(request, obj, form, change)


@admin.register(Notice)
class NoticeAdmin(admin.ModelAdmin):
    list_display = ("user", "message", "created", "read")
    list_filter = ("read",)
    search_fields = ("user__username", "message")
    ordering = ("-created",)


@admin.register(AccountReport)
class AccountReportAdmin(admin.ModelAdmin):
    list_display = ("reported", "reporter", "status", "created", "reviewed")
    list_filter = ("status",)
    search_fields = ("reported__username", "reporter__username", "reason")
    ordering = ("-created",)
