from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [('expenses', '0001_initial')]
    operations = [
        migrations.AddConstraint(
            model_name='expense',
            constraint=models.CheckConstraint(condition=models.Q(amount__gt=0), name='expense_amount_positive'),
        ),
    ]
