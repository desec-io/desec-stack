from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("desecapi", "0049_domain_secure_delegation_since_and_more"),
    ]

    operations = [
        migrations.AddField(
            model_name="token",
            name="throttle_daily_rate",
            field=models.PositiveIntegerField(
                blank=True,
                null=True,
            ),
        ),
    ]
