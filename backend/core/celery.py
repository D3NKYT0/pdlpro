import os

from celery import Celery
from celery.signals import task_prerun

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "core.settings.production")

app = Celery("pdl")
app.config_from_object("django.conf:settings", namespace="CELERY")
app.autodiscover_tasks()


@task_prerun.connect
def apply_integration_overlay(**_kwargs):
    """Aplica no worker as integrações salvas pelo painel antes de cada tarefa.

    O worker não passa pelo middleware HTTP; sem isto ele ficaria só com os valores do .env
    (por exemplo, banco do jogo desligado mesmo após ativá-lo na tela de Integrações). Após o
    primeiro carregamento, só lê a revisão no cache e reaplica quando o painel mudou algo.
    """

    try:
        from apps.staff.infrastructure.integrations import DjangoRuntimeSettingsApplier

        DjangoRuntimeSettingsApplier().refresh_if_stale()
    except Exception:  # noqa: BLE001, S110
        pass
