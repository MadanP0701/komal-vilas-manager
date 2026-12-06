from django.contrib import admin
from .models import Bed, Room, RoomAllocation, RoomFeeHistory


class BedInline(admin.TabularInline):
    model = Bed
    extra = 1


@admin.register(Room)
class RoomAdmin(admin.ModelAdmin):
    list_display = ("room_number", "floor", "capacity", "is_active")
    list_filter = ("floor", "is_active")
    search_fields = ("room_number",)
    inlines = [BedInline]


@admin.register(Bed)
class BedAdmin(admin.ModelAdmin):
    list_display = ("bed_number", "room", "is_active")
    list_filter = ("is_active",)


@admin.register(RoomFeeHistory)
class RoomFeeHistoryAdmin(admin.ModelAdmin):
    list_display = ("room", "monthly_fee", "effective_from")
    list_filter = ("effective_from",)


@admin.register(RoomAllocation)
class RoomAllocationAdmin(admin.ModelAdmin):
    list_display = ("member", "bed", "date_from", "date_to")