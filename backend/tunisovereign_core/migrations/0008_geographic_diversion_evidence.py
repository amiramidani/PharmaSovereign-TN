from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("tunisovereign_core", "0007_pharma_anchor_audit_event")]
    operations = [
        migrations.AddField(
            model_name="anomalyandforecastevent",
            name="diversion_fingerprint",
            field=models.CharField(max_length=64, unique=True, null=True, blank=True),
        ),
        migrations.AddField(
            model_name="anomalyandforecastevent",
            name="diversion_evidence_json",
            field=models.JSONField(default=dict, blank=True),
        ),
    ]
