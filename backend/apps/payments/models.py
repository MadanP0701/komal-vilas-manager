
from django.db import models


class MonthlyBill(models.Model):

    STATUS_CHOICES = [
        ('unpaid', 'Unpaid'),
        ('partial', 'Partially Paid'),
        ('paid', 'Paid'),
    ]

    member = models.ForeignKey(
        'members.Member',
        on_delete=models.PROTECT,
        related_name='monthly_bills'
    )

    # Snapshot the room when the bill is generated so branch/floor reporting
    # remains stable if the resident moves later.
    room = models.ForeignKey(
        'rooms.Room', on_delete=models.SET_NULL, null=True, blank=True,
        related_name='monthly_bills'
    )

    billing_month = models.DateField()

    amount_due = models.DecimalField(
        max_digits=10,
        decimal_places=2
    )

    created_at = models.DateTimeField(auto_now_add=True)

    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["member", "billing_month"], name="uniq_member_month_bill"),
            models.CheckConstraint(condition=models.Q(amount_due__gt=0), name="monthly_bill_amount_positive"),
        ]

    def save(self, *args, **kwargs):
        if self.billing_month:
            self.billing_month = self.billing_month.replace(day=1)
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.member} - {self.billing_month:%B %Y}"


class Payment(models.Model):

    PAYMENT_METHODS = [
        ('cash', 'Cash'),
        ('upi', 'UPI'),
        ('bank', 'Bank Transfer'),
        ('other', 'Not specified'),
    ]

    amount = models.DecimalField(
        max_digits=10,
        decimal_places=2
    )

    payment_method = models.CharField(
        max_length=20,
        choices=PAYMENT_METHODS
    )

    transaction_reference = models.CharField(
        max_length=150,
        blank=True
    )

    payment_date = models.DateTimeField()

    notes = models.TextField(blank=True)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.CheckConstraint(condition=models.Q(amount__gt=0), name="payment_amount_positive"),
        ]

    def __str__(self):
        return f"Payment of Rs. {self.amount}"


class PaymentAllocation(models.Model):

    payment = models.ForeignKey(
        'payments.Payment',
        on_delete=models.PROTECT,
        related_name='allocations'
    )

    bill = models.ForeignKey(
        'payments.MonthlyBill',
        on_delete=models.PROTECT,
        related_name='payment_allocations'
    )

    amount = models.DecimalField(
        max_digits=10,
        decimal_places=2
    )

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.CheckConstraint(condition=models.Q(amount__gt=0), name="payment_allocation_amount_positive"),
        ]

    def __str__(self):
        return f"Rs. {self.amount} - {self.bill}"
