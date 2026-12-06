from django.contrib import admin
from .models import Branch, Floor


class FloorInline(admin.TabularInline):
    model = Floor
    extra = 1


@admin.register(Branch)
class BranchAdmin(admin.ModelAdmin):
    list_display = ("name", "address", "is_active")
    search_fields = ("name", "address")
    list_filter = ("is_active",)
    inlines = [FloorInline]


@admin.register(Floor)
class FloorAdmin(admin.ModelAdmin):
    list_display = ("branch", "floor_number", "name")
    list_filter = ("branch",)