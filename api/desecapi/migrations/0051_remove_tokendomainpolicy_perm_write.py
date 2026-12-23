from django.db import migrations


def reverse_func(apps, schema_editor):
    # Policies granting only some of the permissions become restrictive
    TokenDomainPolicy = apps.get_model("desecapi", "TokenDomainPolicy")
    TokenDomainPolicy.objects.using(schema_editor.connection.alias).filter(
        perm_create=True, perm_update=True, perm_delete=True
    ).update(perm_write=True)


class Migration(migrations.Migration):
    # Separate from the previous migration because the table can't be altered in the same transaction after updating
    # its rows (due to pending events of its deferred triggers).
    dependencies = [
        ("desecapi", "0050_tokendomainpolicy_granular_permissions"),
    ]

    operations = [
        migrations.RunPython(migrations.RunPython.noop, reverse_func),
        migrations.RemoveField(
            model_name="tokendomainpolicy",
            name="perm_write",
        ),
    ]
