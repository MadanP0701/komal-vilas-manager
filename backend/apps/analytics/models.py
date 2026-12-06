from django.db import models


class BusinessProfile(models.Model):
    business_name = models.CharField(max_length=150, default='Komal Vilas')
    contact_person = models.CharField(max_length=150, blank=True)
    phone = models.CharField(max_length=20, blank=True)
    email = models.EmailField(blank=True)
    address = models.TextField(blank=True)
    invoice_prefix = models.CharField(max_length=20, default='KV')
    billing_day = models.PositiveSmallIntegerField(default=1)
    currency = models.CharField(max_length=8, default='INR')
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.business_name

    @classmethod
    def current(cls):
        profile, _ = cls.objects.get_or_create(pk=1)
        return profile
