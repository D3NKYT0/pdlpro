from django.db import migrations
from django.utils.translation import gettext_noop

RESOURCES = (
    ("vote", gettext_noop("Votos"), gettext_noop("Página de votos nos topsites com recompensas."), "Jogos"),
    ("vote-claim", gettext_noop("Resgatar votos"), gettext_noop("Conferir o voto no topsite e receber a recompensa."), "Jogos"),
)


def forwards(apps, schema_editor):
    resource = apps.get_model("programs", "SystemResource")
    for code, name, description, category in RESOURCES:
        resource.objects.get_or_create(
            code=code,
            defaults={"name": name, "description": description, "category": category, "enabled": True},
        )


def backwards(apps, schema_editor):
    apps.get_model("programs", "SystemResource").objects.filter(code__in=[row[0] for row in RESOURCES]).delete()


class Migration(migrations.Migration):
    dependencies = [("programs", "0012_server_display_resources")]
    operations = [migrations.RunPython(forwards, backwards)]
