from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import User


@admin.register(User)
class CustomUserAdmin(UserAdmin):
    list_display = ("username", "email", "role", "suspended_until", "is_staff")
    list_filter = ("role", "is_staff", "is_superuser")
    fieldsets = UserAdmin.fieldsets + (("Campus role", {"fields": ("role", "suspended_until")}),)
    add_fieldsets = UserAdmin.add_fieldsets + (("Campus role", {"fields": ("email", "role")}),)
