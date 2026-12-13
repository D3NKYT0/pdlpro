from django.apps import AppConfig
from django.utils.translation import gettext_lazy as _


class MarketingConfig(AppConfig):
    """Configuração Django do módulo marketing (Meta Pixel + Conversions API e atribuição).

    O método ready registra portas, casos de uso e os ouvintes dos ganchos ``payment.settled`` e
    ``account.linked``. Referencie esta classe em INSTALLED_APPS para habilitar o módulo.
    """

    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.marketing"
    label = "marketing"
    verbose_name = _("Marketing")

    def ready(self):
        from common.di.bootstrap import DependencyInjection

        from .infrastructure.provider import MarketingProvider

        DependencyInjection.add_provider(MarketingProvider())
