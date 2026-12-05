from apps.vote.application.use_cases import (
    ClaimVoteUseCase,
    DeleteTopsiteUseCase,
    DiagnoseTopsiteUseCase,
    GetVoteConfigUseCase,
    GetVotePanelUseCase,
    ListVoteClaimsUseCase,
    SaveTopsiteUseCase,
    SaveVoteSettingsUseCase,
)
from apps.vote.domain.repositories import IVoteCheckGateway, IVoteRepository
from apps.vote.infrastructure.http_gateway import UrllibVoteCheckGateway
from apps.vote.infrastructure.repositories import DjangoVoteRepository
from common.di.container import Container
from common.di.lifetime import Lifetime
from common.di.provider import AppProvider


class VoteProvider(AppProvider):
    """Registra portas, adaptadores e casos de uso do vote reward.

    ``IVoteCheckGateway`` é singleton sem estado; os testes o substituem por um fake para não
    acessar a rede. O AppConfig inclui este provider no catálogo de DependencyInjection.
    """

    def register(self, container: Container) -> None:
        container.register(IVoteRepository, DjangoVoteRepository, lifetime=Lifetime.SCOPED)
        container.register(IVoteCheckGateway, UrllibVoteCheckGateway, lifetime=Lifetime.SINGLETON)
        for use_case in (
            GetVotePanelUseCase,
            ClaimVoteUseCase,
            GetVoteConfigUseCase,
            SaveVoteSettingsUseCase,
            SaveTopsiteUseCase,
            DeleteTopsiteUseCase,
            DiagnoseTopsiteUseCase,
            ListVoteClaimsUseCase,
        ):
            container.register_self(use_case, lifetime=Lifetime.TRANSIENT)
