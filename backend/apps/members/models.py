
from django.db import models


class Member(models.Model):

    GENDER_CHOICES = [
        ('male', 'Male'),
        ('female', 'Female'),
        ('other', 'Other'),
    ]

    full_name = models.CharField(max_length=150)

    phone_number = models.CharField(max_length=15, blank=True)

    alternate_phone = models.CharField(
        max_length=15,
        blank=True
    )

    email = models.EmailField(blank=True)

    gender = models.CharField(
        max_length=10,
        choices=GENDER_CHOICES,
        blank=True
    )

    permanent_address = models.TextField(blank=True)

    guardian_name = models.CharField(
        max_length=150,
        blank=True
    )

    guardian_phone = models.CharField(
        max_length=15,
        blank=True
    )

    date_of_joining = models.DateField()

    is_active = models.BooleanField(default=True)

    notes = models.TextField(blank=True)

    created_at = models.DateTimeField(auto_now_add=True)

    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.full_name
