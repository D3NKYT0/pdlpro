from apps.marketing.application.hooks import MetaGameAccountHook, MetaPurchaseHook
from apps.marketing.application.use_cases import (
    FlushConversionsUseCase,
    PurgeSentConversionsUseCase,
    SyncMarketingStateUseCase,
    TrackBrowserEventUseCase,
    TrackServerEventUseCase,
)
from apps.marketing.domain.repositories import (
    IConversionDispatcher,
    IConversionOutbox,
    IIdentityReader,
    IMarketingProfileRepository,
    IMetaConversionsGateway,
    IMetaSettings,
)
from apps.marketing.infrastructure.dispatcher import ConfiguredConversionDispatcher
from apps.marketing.infrastructure.meta_gateway import UrllibMetaConversionsGateway
from apps.marketing.infrastructure.repositories import (
    DjangoConversionOutbox,
    DjangoIdentityReader,
    DjangoMarketingProfileRepository,
    DjangoMetaSettings,
)
from common.di.container import Container
from common.di.lifetime import Lifetime
from common.di.provider import AppProvider
from common.hooks import IHookBus


def _server_event_use_case() -> TrackServerEventUseCase:
    """Escopo novo por gancho: o publicador pode estar fora de uma requisição (webhook, Celery)."""

    from common.di.bootstrap import DependencyInjection

    return DependencyInjection.root().create_scope().resolve(TrackServerEventUseCase)


class MarketingProvider(AppProvider):
    """Registra a Conversions API da Meta: portas, casos de uso e ouvintes dos ganchos do core.

    ``IMetaConversionsGateway`` é o único ponto que acessa a rede; os testes o substituem.
    """

    def register(self, container: Container) -> None:
        container.register(IMetaSettings, DjangoMetaSettings, lifetime=Lifetime.SINGLETON)
        container.register(IIdentityReader, DjangoIdentityReader, lifetime=Lifetime.SCOPED)
        container.register(IMarketingProfileRepository, DjangoMarketingProfileRepository, lifetime=Lifetime.SCOPED)
        container.register(IConversionOutbox, DjangoConversionOutbox, lifetime=Lifetime.SCOPED)
        container.register(IMetaConversionsGateway, UrllibMetaConversionsGateway, lifetime=Lifetime.SINGLETON)
        container.register(IConversionDispatcher, ConfiguredConversionDispatcher, lifetime=Lifetime.SINGLETON)
        for use_case in (
            TrackBrowserEventUseCase,
            TrackServerEventUseCase,
            SyncMarketingStateUseCase,
            FlushConversionsUseCase,
            PurgeSentConversionsUseCase,
        ):
            container.register_self(use_case, lifetime=Lifetime.TRANSIENT)
        hooks = container.resolve(IHookBus)
        hooks.add(MetaPurchaseHook(_server_event_use_case))
        hooks.add(MetaGameAccountHook(_server_event_use_case))
