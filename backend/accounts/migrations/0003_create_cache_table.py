from django.core.management import call_command
from django.db import migrations


def create_cache_table(apps, schema_editor):
    """Rate limits need this table, so a normal migrate must be enough to create it."""
    call_command("createcachetable", database=schema_editor.connection.alias, verbosity=0)


class Migration(migrations.Migration):
    dependencies = [("accounts", "0002_role_publisher_loginchallenge")]

    operations = [migrations.RunPython(create_cache_table, migrations.RunPython.noop)]
