from django.conf import settings
from django.db import models


class AuditLog(models.Model):

    ACTION_CHOICES = [
        ('create', 'Created'),
        ('update', 'Updated'),
        ('delete', 'Deleted'),
        ('payment', 'Payment Recorded'),
        ('login', 'Logged In'),
        ('logout', 'Logged Out'),
    ]

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name='audit_logs'
    )

    action = models.CharField(
        max_length=20,
        choices=ACTION_CHOICES
    )

    model_name = models.CharField(
        max_length=100
    )

    object_id = models.CharField(
        max_length=100
    )

    description = models.TextField()

    timestamp = models.DateTimeField(
        auto_now_add=True
    )

    metadata = models.JSONField(
        default=dict,
        blank=True
    )

    def __str__(self):
        return f"{self.user} - {self.action} - {self.model_name}"

