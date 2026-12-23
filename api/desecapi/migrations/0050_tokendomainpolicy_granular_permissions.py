from django.db import migrations, models
from django.db.models import F


def forwards_func(apps, schema_editor):
    TokenDomainPolicy = apps.get_model("desecapi", "TokenDomainPolicy")
    TokenDomainPolicy.objects.using(schema_editor.connection.alias).update(
        perm_create=F("perm_write"),
        perm_update=F("perm_write"),
        perm_delete=F("perm_write"),
    )


class Migration(migrations.Migration):
    dependencies = [
        ("desecapi", "0049_domain_secure_delegation_since_and_more"),
    ]

    operations = [
        migrations.AddField(
            model_name="tokendomainpolicy",
            name="perm_create",
            field=models.BooleanField(default=False),
        ),
        migrations.AddField(
            model_name="tokendomainpolicy",
            name="perm_update",
            field=models.BooleanField(default=False),
        ),
        migrations.AddField(
            model_name="tokendomainpolicy",
            name="perm_delete",
            field=models.BooleanField(default=False),
        ),
        migrations.RunPython(forwards_func, migrations.RunPython.noop),
    ]
