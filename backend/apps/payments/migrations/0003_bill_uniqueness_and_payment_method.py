from django.db import migrations, models


def merge_duplicate_monthly_bills(apps, schema_editor):
    MonthlyBill = apps.get_model('payments', 'MonthlyBill')
    PaymentAllocation = apps.get_model('payments', 'PaymentAllocation')
    db = schema_editor.connection.alias
    # Normalize legacy manually entered dates to the first day of their month.
    for bill in MonthlyBill.objects.using(db).all().iterator():
        normalized = bill.billing_month.replace(day=1)
        if bill.billing_month != normalized:
            MonthlyBill.objects.using(db).filter(pk=bill.pk).update(billing_month=normalized)
    groups = list(MonthlyBill.objects.using(db).values('member_id', 'billing_month')
                  .annotate(total=models.Count('id')).filter(total__gt=1))
    for group in groups:
        bills = list(MonthlyBill.objects.using(db).filter(
            member_id=group['member_id'], billing_month=group['billing_month']
        ).order_by('created_at', 'pk'))
        keeper = bills[0]
        # Preserve the largest issued amount rather than accidentally doubling rent.
        keeper.amount_due = max((bill.amount_due for bill in bills), default=keeper.amount_due)
        newest_with_room = next((bill for bill in reversed(bills) if bill.room_id), None)
        if newest_with_room:
            keeper.room_id = newest_with_room.room_id
        keeper.save(using=db, update_fields=['amount_due', 'room'])
        for duplicate in bills[1:]:
            PaymentAllocation.objects.using(db).filter(bill_id=duplicate.pk).update(bill_id=keeper.pk)
            duplicate.delete(using=db)


class Migration(migrations.Migration):
    dependencies = [('payments', '0002_monthlybill_room_snapshot')]
    operations = [
        migrations.RunPython(merge_duplicate_monthly_bills, migrations.RunPython.noop),
        migrations.AddConstraint(
            model_name='monthlybill',
            constraint=models.UniqueConstraint(fields=('member', 'billing_month'), name='uniq_member_month_bill'),
        ),
        migrations.AddConstraint(
            model_name='monthlybill',
            constraint=models.CheckConstraint(condition=models.Q(amount_due__gt=0), name='monthly_bill_amount_positive'),
        ),
        migrations.AddConstraint(
            model_name='payment',
            constraint=models.CheckConstraint(condition=models.Q(amount__gt=0), name='payment_amount_positive'),
        ),
        migrations.AddConstraint(
            model_name='paymentallocation',
            constraint=models.CheckConstraint(condition=models.Q(amount__gt=0), name='payment_allocation_amount_positive'),
        ),
        migrations.AlterField(
            model_name='payment', name='payment_method',
            field=models.CharField(choices=[('cash', 'Cash'), ('upi', 'UPI'), ('bank', 'Bank Transfer'), ('other', 'Not specified')], max_length=20),
        ),
    ]
