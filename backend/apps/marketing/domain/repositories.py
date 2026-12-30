"""Portas do rastreamento de conversões. Implementações em ``infrastructure/``."""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Sequence
from uuid import UUID

from apps.marketing.domain.entities import (
    AttributionTouch,
    BrowserContext,
    ConversionEvent,
    DeliveryResult,
    MarketingProfile,
    MetaConfig,
    MetaPixel,
    QueuedConversion,
    UserIdentity,
)


class IMetaSettings(ABC):
    """Lê a configuração efetiva (``.env`` + painel de integrações)."""

    @abstractmethod
    def config(self) -> MetaConfig:
        raise NotImplementedError


class IIdentityReader(ABC):
    """Lê os dados do jogador usados no Advanced Matching."""

    @abstractmethod
    def get_identity(self, user_id: UUID) -> UserIdentity | None:
        raise NotImplementedError


class IMarketingProfileRepository(ABC):
    """Persiste consentimento, último contexto do navegador e atribuição por usuário."""

    @abstractmethod
    def get(self, user_id: UUID) -> MarketingProfile | None:
        raise NotImplementedError

    @abstractmethod
    def save_context(self, user_id: UUID, *, consent: bool, context: BrowserContext) -> None:
        """Grava consentimento e sinais. Com ``consent`` falso, apaga os sinais guardados."""

        raise NotImplementedError

    @abstractmethod
    def save_attribution(
        self, user_id: UUID, *, first_touch: AttributionTouch | None, last_touch: AttributionTouch
    ) -> None:
        """Grava o último toque e, quando informado, o primeiro."""

        raise NotImplementedError


class IConversionOutbox(ABC):
    """Fila de saída persistida: o evento sobrevive a falhas de rede e é reenviado."""

    @abstractmethod
    def enqueue(self, event: ConversionEvent, pixel_ids: Sequence[str]) -> bool:
        """Grava uma cópia do evento por pixel.

        Devolve False quando todos os pixels já tinham o mesmo ``event_name``+``event_id``.
        """

        raise NotImplementedError

    @abstractmethod
    def claim_pending(self, limit: int, max_attempts: int) -> list[QueuedConversion]:
        raise NotImplementedError

    @abstractmethod
    def mark_sent(self, ids: Sequence[UUID], *, events_received: int = 0, trace_id: str = "") -> None:
        raise NotImplementedError

    @abstractmethod
    def mark_failed(self, ids: Sequence[UUID], error: str, *, final: bool) -> None:
        """Registra a falha; ``final`` encerra as tentativas daqueles registros."""

        raise NotImplementedError

    @abstractmethod
    def purge_sent(self, older_than_days: int) -> int:
        raise NotImplementedError


class IMetaConversionsGateway(ABC):
    """Fronteira HTTP com a Graph API (``POST /{pixel_id}/events``)."""

    @abstractmethod
    def send(self, config: MetaConfig, pixel: MetaPixel, events: Sequence[dict]) -> DeliveryResult:
        raise NotImplementedError


class IConversionDispatcher(ABC):
    """Agenda o envio da fila sem bloquear a requisição do jogador."""

    @abstractmethod
    def schedule_flush(self) -> None:
        raise NotImplementedError
