
from django.db import models


class Branch(models.Model):

    name = models.CharField(
        max_length=150,
        unique=True
    )

    address = models.TextField()

    is_active = models.BooleanField(default=True)

    created_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['floor', 'room_number'],
                name='unique_room_number_per_floor'
            )
        ]

    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.name


class Floor(models.Model):

    branch = models.ForeignKey(
        'branches.Branch',
        on_delete=models.PROTECT,
        related_name='floors'
    )

    floor_number = models.CharField(max_length=20)

    name = models.CharField(
        max_length=100,
        blank=True
    )

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['branch', 'floor_number'],
                name='unique_floor_per_branch'
            )
        ]

    def __str__(self):
        return f"{self.branch.name} - Floor {self.floor_number}"
