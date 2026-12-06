from django.db import migrations, models


def keep_latest_rent_per_effective_date(apps, schema_editor):
    RoomFeeHistory = apps.get_model('rooms', 'RoomFeeHistory')
    db = schema_editor.connection.alias
    groups = list(RoomFeeHistory.objects.using(db).values('room_id', 'effective_from')
                  .annotate(total=models.Count('id')).filter(total__gt=1))
    for group in groups:
        records = list(RoomFeeHistory.objects.using(db).filter(
            room_id=group['room_id'], effective_from=group['effective_from']
        ).order_by('-created_at', '-pk'))
        # Multiple prices recorded for the same effective date are ambiguous;
        # retain the latest entered value as the authoritative one.
        for duplicate in records[1:]:
            duplicate.delete(using=db)


class Migration(migrations.Migration):
    dependencies = [
        ('rooms', '0001_initial'),
        ('branches', '0002_unique_floor_per_branch'),
    ]
    operations = [
        migrations.RunPython(keep_latest_rent_per_effective_date, migrations.RunPython.noop),
        migrations.AddConstraint(
            model_name='room',
            constraint=models.UniqueConstraint(fields=('floor', 'room_number'), name='uniq_room_number_per_floor'),
        ),
        migrations.AddConstraint(
            model_name='room',
            constraint=models.CheckConstraint(condition=models.Q(capacity__gte=1), name='room_capacity_at_least_one'),
        ),
        migrations.AddConstraint(
            model_name='bed',
            constraint=models.UniqueConstraint(fields=('room', 'bed_number'), name='uniq_bed_number_per_room'),
        ),
        migrations.AddConstraint(
            model_name='roomfeehistory',
            constraint=models.UniqueConstraint(fields=('room', 'effective_from'), name='uniq_room_rent_effective_date'),
        ),
        migrations.AddConstraint(
            model_name='roomfeehistory',
            constraint=models.CheckConstraint(condition=models.Q(monthly_fee__gt=0), name='room_rent_must_be_positive'),
        ),
    ]
