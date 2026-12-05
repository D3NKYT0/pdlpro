from django.apps import AppConfig
from django.utils.translation import gettext_lazy as _


class VoteConfig(AppConfig):
    """Configuração Django do módulo vote (vote reward dos topsites de Lineage 2).

    O método ready registra as dependências do módulo no catálogo de DI. Referencie esta classe
    em INSTALLED_APPS para habilitar o módulo.
    """

    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.vote"
    label = "vote"
    verbose_name = _("Votos")

    def ready(self):
        from common.di.bootstrap import DependencyInjection

        from .infrastructure.provider import VoteProvider

        DependencyInjection.add_provider(VoteProvider())
