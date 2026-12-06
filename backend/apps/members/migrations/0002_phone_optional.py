from django.db import migrations, models


def normalize_placeholder_phones(apps, schema_editor):
    Member = apps.get_model('members', 'Member')
    from django.db.models import Q
    Member.objects.using(schema_editor.connection.alias).filter(
        Q(phone_number__iexact='NA') | Q(phone_number__iexact='N/A') | Q(phone_number='-')
    ).update(phone_number='')


class Migration(migrations.Migration):
    dependencies = [('members', '0001_initial')]
    operations = [
        migrations.RunPython(normalize_placeholder_phones, migrations.RunPython.noop),
        migrations.AlterField(
            model_name='member', name='phone_number',
            field=models.CharField(blank=True, max_length=15),
        ),
    ]
