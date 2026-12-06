from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [('branches', '0001_initial')]
    operations = [
        migrations.AddConstraint(
            model_name='floor',
            constraint=models.UniqueConstraint(fields=('branch', 'floor_number'), name='uniq_floor_number_per_branch'),
        ),
    ]
