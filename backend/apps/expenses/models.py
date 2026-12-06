
from django.db import models


class ExpenseCategory(models.Model):

    name = models.CharField(max_length=100, unique=True)

    description = models.TextField(blank=True)

    is_active = models.BooleanField(default=True)

    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.name


class Expense(models.Model):

    EXPENSE_TYPES = [
        ('branch', 'Branch Expense'),
        ('shared', 'Shared Business Expense'),
    ]

    PAYMENT_METHODS = [
        ('cash', 'Cash'),
        ('upi', 'UPI'),
        ('bank', 'Bank Transfer'),
    ]

    expense_type = models.CharField(
        max_length=10,
        choices=EXPENSE_TYPES
    )

    branch = models.ForeignKey(
        'branches.Branch',
        on_delete=models.PROTECT,
        related_name='expenses',
        null=True,
        blank=True
    )

    category = models.ForeignKey(
        'expenses.ExpenseCategory',
        on_delete=models.PROTECT,
        related_name='expenses'
    )

    amount = models.DecimalField(
        max_digits=12,
        decimal_places=2
    )

    expense_date = models.DateField()

    description = models.TextField()

    payment_method = models.CharField(
        max_length=20,
        choices=PAYMENT_METHODS
    )

    created_at = models.DateTimeField(auto_now_add=True)

    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.CheckConstraint(condition=models.Q(amount__gt=0), name="expense_amount_positive"),
        ]

    def __str__(self):
        return f"{self.category} - Rs. {self.amount}"

