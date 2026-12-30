"""Casos de uso da Conversions API da Meta.

Fluxo: o navegador dispara o Pixel com um ``event_id`` e pede ao servidor para repetir o mesmo
evento (``TrackBrowserEventUseCase``). Compras e contas de jogo nascem no servidor
(``TrackServerEventUseCase``, chamado pelos ganchos do core). Todos entram numa fila de saída
persistida; ``FlushConversionsUseCase`` envia em lote e reenvia falhas.

Nada é enfileirado sem consentimento de marketing nem com a integração desligada.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from apps.marketing.domain.entities import (
    BROWSER_EVENTS,
    MAX_DELIVERY_ATTEMPTS,
    SERVER_EVENTS,
    AttributionTouch,
    BrowserContext,
    ConversionEvent,
    QueuedConversion,
    TrackResult,
)
from apps.marketing.domain.hashing import (
    build_user_data,
    clean_fbc,
    fbc_from_fbclid,
    has_match_keys,
    is_valid_event_id,
    sanitize_custom_data,
)
from apps.marketing.domain.repositories import (
    IConversionDispatcher,
    IConversionOutbox,
    IIdentityReader,
    IMarketingProfileRepository,
    IMetaConversionsGateway,
    IMetaSettings,
)
from common.architecture.base import UnitOfWork

ACTION_SOURCE_WEBSITE = "website"
MAX_BATCH = 500  # A Graph API aceita até 1000 eventos por requisição.
MAX_ATTEMPTS = MAX_DELIVERY_ATTEMPTS


@dataclass(frozen=True, slots=True)
class TrackBrowserEventInput:
    """Evento que o navegador já enviou ao Pixel e pede para repetir pelo servidor.

    ``marketing_consent`` reflete o banner de cookies; ``user_id`` vem da sessão (nunca do corpo).
    ``fbclid`` permite montar ``fbc`` quando o cookie ``_fbc`` ainda não existe.
    """

    event_name: str
    event_id: str
    context: BrowserContext
    marketing_consent: bool
    user_id: UUID | None = None
    custom_data: dict[str, Any] = field(default_factory=dict)
    fbclid: str = ""


@dataclass(frozen=True, slots=True)
class TrackServerEventInput:
    """Evento originado no servidor para um usuário (compra aprovada, conta de jogo criada)."""

    user_id: UUID
    event_name: str
    event_id: str
    custom_data: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class SyncMarketingStateInput:
    """Estado do navegador de um jogador logado: consentimento, sinais e atribuição."""

    user_id: UUID
    marketing_consent: bool
    context: BrowserContext
    first_touch: AttributionTouch | None = None
    last_touch: AttributionTouch | None = None
    fbclid: str = ""


def _resolve_fbc(context: BrowserContext, fbclid: str, now: float) -> BrowserContext:
    if clean_fbc(context.fbc) or not fbclid:
        return context
    return replace(context, fbc=fbc_from_fbclid(fbclid, int(now * 1000)))


class TrackBrowserEventUseCase:
    """Enfileira a cópia servidor de um evento do Pixel, com o mesmo ``event_id``.

    Com sessão, acrescenta e-mail, nome, país e ID do jogador (em hash) e atualiza o perfil de
    marketing com os sinais do navegador. Ignora (sem erro) quando a integração está desligada
    ou não há consentimento, para que o site nunca quebre por causa do rastreamento.
    """

    def __init__(
        self,
        settings: IMetaSettings,
        identities: IIdentityReader,
        profiles: IMarketingProfileRepository,
        outbox: IConversionOutbox,
        dispatcher: IConversionDispatcher,
        unit_of_work: UnitOfWork,
        clock: Callable[[], float] = time.time,
    ) -> None:
        self._settings = settings
        self._identities = identities
        self._profiles = profiles
        self._outbox = outbox
        self._dispatcher = dispatcher
        self._unit_of_work = unit_of_work
        self._clock = clock

    def execute(self, data: TrackBrowserEventInput) -> TrackResult:
        if data.event_name not in BROWSER_EVENTS:
            return TrackResult(queued=False, reason="event_not_allowed")
        if not is_valid_event_id(data.event_id):
            return TrackResult(queued=False, reason="invalid_event_id")
        if not data.marketing_consent:
            return TrackResult(queued=False, reason="no_consent")
        if not self._settings.config().enabled:
            return TrackResult(queued=False, reason="disabled")
        now = self._clock()
        context = _resolve_fbc(data.context, data.fbclid, now)
        identity = self._identities.get_identity(data.user_id) if data.user_id else None
        user_data = build_user_data(identity, context)
        if not has_match_keys(user_data):
            return TrackResult(queued=False, reason="no_match_keys")
        event = ConversionEvent(
            event_name=data.event_name,
            event_id=data.event_id,
            event_time=int(now),
            action_source=ACTION_SOURCE_WEBSITE,
            event_source_url=context.source_url,
            user_data=user_data,
            custom_data=sanitize_custom_data(data.custom_data),
        )
        with self._unit_of_work:
            if data.user_id:
                self._profiles.save_context(data.user_id, consent=True, context=context)
            queued = self._outbox.enqueue(event, self._settings.config().pixel_ids)
        if queued:
            self._dispatcher.schedule_flush()
        return TrackResult(queued=queued, reason="" if queued else "duplicate", event_id=data.event_id)


class TrackServerEventUseCase:
    """Enfileira um evento do servidor usando o último contexto consentido do jogador.

    Sem perfil ou sem consentimento de marketing guardado, nada é enviado. O ``event_id`` deve
    ser determinístico (ex.: ``purchase.<pedido>``) para casar com o Pixel e evitar repetição.
    """

    def __init__(
        self,
        settings: IMetaSettings,
        identities: IIdentityReader,
        profiles: IMarketingProfileRepository,
        outbox: IConversionOutbox,
        dispatcher: IConversionDispatcher,
        unit_of_work: UnitOfWork,
        clock: Callable[[], float] = time.time,
    ) -> None:
        self._settings = settings
        self._identities = identities
        self._profiles = profiles
        self._outbox = outbox
        self._dispatcher = dispatcher
        self._unit_of_work = unit_of_work
        self._clock = clock

    def execute(self, data: TrackServerEventInput) -> TrackResult:
        if data.event_name not in SERVER_EVENTS:
            return TrackResult(queued=False, reason="event_not_allowed")
        if not self._settings.config().enabled:
            return TrackResult(queued=False, reason="disabled")
        profile = self._profiles.get(data.user_id)
        if profile is None or not profile.marketing_consent:
            return TrackResult(queued=False, reason="no_consent")
        identity = self._identities.get_identity(data.user_id)
        user_data = build_user_data(identity, profile.context)
        if not has_match_keys(user_data):
            return TrackResult(queued=False, reason="no_match_keys")
        event = ConversionEvent(
            event_name=data.event_name,
            event_id=data.event_id,
            event_time=int(self._clock()),
            action_source=ACTION_SOURCE_WEBSITE,
            event_source_url=profile.context.source_url,
            user_data=user_data,
            custom_data=dict(data.custom_data),
        )
        with self._unit_of_work:
            queued = self._outbox.enqueue(event, self._settings.config().pixel_ids)
        if queued:
            self._dispatcher.schedule_flush()
        return TrackResult(queued=queued, reason="" if queued else "duplicate", event_id=data.event_id)


class SyncMarketingStateUseCase:
    """Atualiza consentimento, sinais do navegador e atribuição (UTMs) de um jogador logado.

    Revogar o consentimento apaga ``fbp``/``fbc``/IP/user agent guardados; a atribuição de
    campanha continua, pois é dado do próprio site e não é enviada à Meta. O primeiro toque só
    é gravado se ainda não existir.
    """

    def __init__(
        self,
        profiles: IMarketingProfileRepository,
        unit_of_work: UnitOfWork,
        clock: Callable[[], float] = time.time,
    ) -> None:
        self._profiles = profiles
        self._unit_of_work = unit_of_work
        self._clock = clock

    def execute(self, data: SyncMarketingStateInput) -> dict[str, Any]:
        now = self._clock()
        context = _resolve_fbc(data.context, data.fbclid, now) if data.marketing_consent else BrowserContext()
        stamp = datetime.fromtimestamp(now, tz=UTC)
        with self._unit_of_work:
            self._profiles.save_context(data.user_id, consent=data.marketing_consent, context=context)
            last = data.last_touch
            if last is not None and not last.is_empty():
                last = last if last.captured_at else replace(last, captured_at=stamp)
                current = self._profiles.get(data.user_id)
                first = None
                if current is None or current.first_touch is None:
                    first = data.first_touch if data.first_touch and not data.first_touch.is_empty() else last
                    first = first if first.captured_at else replace(first, captured_at=stamp)
                self._profiles.save_attribution(data.user_id, first_touch=first, last_touch=last)
        profile = self._profiles.get(data.user_id)
        return {
            "marketing_consent": bool(profile and profile.marketing_consent),
            "first_touch": profile.first_touch.as_dict() if profile and profile.first_touch else None,
            "last_touch": profile.last_touch.as_dict() if profile and profile.last_touch else None,
        }


@dataclass(frozen=True, slots=True)
class FlushResult:
    """Resumo de um envio de lote."""

    sent: int = 0
    failed: int = 0
    skipped: str = ""


class FlushConversionsUseCase:
    """Envia a fila pendente à Graph API em lote, um pedido por pixel com o token dele.

    Sucesso marca como enviado; falha transitória volta para a fila até ``MAX_ATTEMPTS``; erro
    definitivo (token inválido, payload recusado) marca como falha final para não insistir. Um
    pixel com erro não atrasa os outros. Eventos de um pixel retirado da configuração viram
    falha final.
    """

    def __init__(
        self,
        settings: IMetaSettings,
        outbox: IConversionOutbox,
        gateway: IMetaConversionsGateway,
    ) -> None:
        self._settings = settings
        self._outbox = outbox
        self._gateway = gateway

    def execute(self, limit: int = MAX_BATCH) -> FlushResult:
        config = self._settings.config()
        if not config.enabled:
            return FlushResult(skipped="disabled")
        batch = self._outbox.claim_pending(min(max(limit, 1), MAX_BATCH), MAX_ATTEMPTS)
        if not batch:
            return FlushResult()
        groups: dict[str, list[QueuedConversion]] = {}
        for item in batch:
            groups.setdefault(item.pixel_id, []).append(item)
        sent = failed = 0
        for pixel_id, items in groups.items():
            ids = [item.id for item in items]
            pixel = config.pixel(pixel_id)
            if pixel is None:
                self._outbox.mark_failed(ids, "pixel_not_configured", final=True)
                failed += len(ids)
                continue
            result = self._gateway.send(config, pixel, [item.payload for item in items])
            if result.ok:
                self._outbox.mark_sent(ids, events_received=result.events_received, trace_id=result.trace_id)
                sent += len(ids)
            else:
                error = f"{result.error} (fbtrace_id {result.trace_id})" if result.trace_id else result.error
                self._outbox.mark_failed(ids, error, final=not result.retryable)
                failed += len(ids)
        return FlushResult(sent=sent, failed=failed)


class PurgeSentConversionsUseCase:
    """Remove eventos já entregues há mais de ``days`` dias (a fila não guarda histórico longo)."""

    def __init__(self, outbox: IConversionOutbox) -> None:
        self._outbox = outbox

    def execute(self, days: int = 7) -> int:
        return self._outbox.purge_sent(max(days, 1))
