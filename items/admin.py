from django.contrib import admin

from .models import Item, Tag


@admin.register(Tag)
class TagAdmin(admin.ModelAdmin):
    list_display = ("name",)
    search_fields = ("name",)


@admin.register(Item)
class ItemAdmin(admin.ModelAdmin):
    list_display = ("title", "type", "status", "location", "date", "owner", "created")
    list_filter = ("status", "type", "location", "tags")
    search_fields = ("title", "description", "location_details", "owner__username")
    filter_horizontal = ("tags",)
    raw_id_fields = ("owner", "claimed_by")
    readonly_fields = ("created", "updated")
