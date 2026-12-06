from django.db import migrations, models

class Migration(migrations.Migration):
    initial = True
    dependencies = []
    operations = [migrations.CreateModel(name='BusinessProfile', fields=[
        ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
        ('business_name', models.CharField(default='Komal Vilas', max_length=150)),
        ('contact_person', models.CharField(blank=True, max_length=150)),
        ('phone', models.CharField(blank=True, max_length=20)),
        ('email', models.EmailField(blank=True, max_length=254)),
        ('address', models.TextField(blank=True)),
        ('invoice_prefix', models.CharField(default='KV', max_length=20)),
        ('billing_day', models.PositiveSmallIntegerField(default=1)),
        ('currency', models.CharField(default='INR', max_length=8)),
        ('updated_at', models.DateTimeField(auto_now=True)),
    ])]
