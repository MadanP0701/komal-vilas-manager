from django.db import models


class Room(models.Model):

    room_number = models.CharField(max_length=20)

    floor = models.ForeignKey(
        'branches.Floor',
        on_delete=models.PROTECT,
        related_name='rooms'
    )

    capacity = models.PositiveIntegerField()

    is_active = models.BooleanField(default=True)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["floor", "room_number"], name="uniq_room_number_per_floor"),
            models.CheckConstraint(condition=models.Q(capacity__gte=1), name="room_capacity_at_least_one"),
        ]

    def __str__(self):
        return f"{self.floor} - Room {self.room_number}"

class Bed(models.Model):

    room = models.ForeignKey(
        'rooms.Room',
        on_delete=models.PROTECT,
        related_name='beds'
    )

    bed_number = models.CharField(max_length=20)

    is_active = models.BooleanField(default=True)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["room", "bed_number"], name="uniq_bed_number_per_room"),
        ]

    def __str__(self):
        return f"{self.room} - Bed {self.bed_number}"


class RoomFeeHistory(models.Model):

    room = models.ForeignKey(
        'rooms.Room',
        on_delete=models.PROTECT,
        related_name='fee_history'
    )

    monthly_fee = models.DecimalField(
        max_digits=10,
        decimal_places=2
    )

    effective_from = models.DateField()

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["room", "effective_from"], name="uniq_room_rent_effective_date"),
            models.CheckConstraint(condition=models.Q(monthly_fee__gt=0), name="room_rent_must_be_positive"),
        ]

    def __str__(self):
        return (
            f"{self.room} - Rs. {self.monthly_fee} "
            f"from {self.effective_from}"
        )


class RoomAllocation(models.Model):

    member = models.ForeignKey(
        'members.Member',
        on_delete=models.PROTECT,
        related_name='room_allocations'
    )

    bed = models.ForeignKey(
        'rooms.Bed',
        on_delete=models.PROTECT,
        related_name='allocations'
    )

    date_from = models.DateField()

    date_to = models.DateField(
        null=True,
        blank=True
    )

    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.member} - {self.bed}"

