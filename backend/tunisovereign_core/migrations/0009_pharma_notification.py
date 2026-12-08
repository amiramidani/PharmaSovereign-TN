from django.db import migrations, models

class Migration(migrations.Migration):
    dependencies = [("tunisovereign_core", "0008_geographic_diversion_evidence")]
    operations = [migrations.CreateModel(name="PharmaNotification", fields=[
        ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
        ("event_key", models.CharField(max_length=100, unique=True)),
        ("kind", models.CharField(max_length=16)),
        ("message", models.TextField()),
        ("created_at", models.DateTimeField(auto_now_add=True)),
    ])]
