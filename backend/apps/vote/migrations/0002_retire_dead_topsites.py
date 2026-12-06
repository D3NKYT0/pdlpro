"""Desativa topsites retirados do catálogo (Hopzone.eu, iTopZ e L2 TopGameServer).

Os três deixaram de responder (site fora do ar, lista redirecionada para fora e bloqueio
do Cloudflare). Linhas já cadastradas ficam inativas e viram ``custom`` para a equipe
editar ou apagar; os votos e o histórico continuam intactos.
"""

from django.db import migrations

RETIRED = ("hopzone_eu", "itopz", "l2topgameserver")


def retire(apps, schema_editor):
    Topsite = apps.get_model("vote", "Topsite")
    Topsite.objects.filter(provider__in=RETIRED).update(enabled=False, provider="custom")


class Migration(migrations.Migration):
    dependencies = [("vote", "0001_initial")]

    operations = [migrations.RunPython(retire, migrations.RunPython.noop)]
