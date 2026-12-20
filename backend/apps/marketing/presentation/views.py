"""Endpoints do rastreamento de conversões (Meta Pixel + Conversions API)."""

from __future__ import annotations

from django.utils.translation import gettext_lazy
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response

from apps.accounts.presentation.throttling import (
    ConfiguredAnonRateThrottle,
    ConfiguredUserRateThrottle,
)
from apps.marketing.application.use_cases import (
    SyncMarketingStateInput,
    SyncMarketingStateUseCase,
    TrackBrowserEventInput,
    TrackBrowserEventUseCase,
)
from apps.marketing.domain.entities import (
    ATTRIBUTION_FIELDS,
    AttributionTouch,
    BrowserContext,
)
from apps.marketing.presentation.serializers import (
    MarketingStateSerializer,
    TrackEventSerializer,
)
from common.client_ip import extract_client_ip
from common.views import InjectedAPIView


class TrackingAnonThrottle(ConfiguredAnonRateThrottle):
    """Limita eventos de visitantes por IP (escopo ``tracking_event``)."""

    scope = "tracking_event"


class TrackingUserThrottle(ConfiguredUserRateThrottle):
    """Limita eventos de jogadores logados (escopo ``tracking_event``)."""

    scope = "tracking_event"


def browser_context(request, data: dict) -> BrowserContext:
    """Junta IP/user agent da requisição com os cookies do Pixel (corpo tem precedência)."""

    cookies = getattr(request, "COOKIES", {}) or {}
    return BrowserContext(
        ip=extract_client_ip(request) or "",
        user_agent=str(request.META.get("HTTP_USER_AGENT", ""))[:500],
        fbp=data.get("fbp") or str(cookies.get("_fbp", ""))[:120],
        fbc=data.get("fbc") or str(cookies.get("_fbc", ""))[:600],
        source_url=data.get("event_source_url", ""),
    )


def _touch(data: dict | None) -> AttributionTouch | None:
    if not data:
        return None
    return AttributionTouch(
        **{name: str(data.get(name) or "") for name in ATTRIBUTION_FIELDS},
        captured_at=data.get("captured_at"),
    )


class TrackMetaEventView(InjectedAPIView):
    """Recebe a cópia de um evento do Pixel e a enfileira para a Conversions API.

    Implementa POST; aberto a visitantes ([AllowAny]). Com sessão, o jogador é identificado pelo
    cookie de autenticação (nunca pelo corpo). Sempre responde 202: um evento ignorado (sem
    consentimento, integração desligada, duplicado) não é erro para o site.
    """

    permission_classes = [AllowAny]
    throttle_classes = (TrackingAnonThrottle, TrackingUserThrottle)

    @extend_schema(
        tags=["Marketing"],
        request=TrackEventSerializer,
        summary=gettext_lazy("Registrar evento de conversão"),
        description=gettext_lazy(
            "Repete pelo servidor um evento já enviado ao Meta Pixel, com o mesmo event_id para deduplicação."
        ),
    )
    def post(self, request):
        serializer = TrackEventSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        user = getattr(request, "user", None)
        user_id = user.id if getattr(user, "is_authenticated", False) else None
        result = self.resolve(TrackBrowserEventUseCase).execute(
            TrackBrowserEventInput(
                event_name=data["event_name"],
                event_id=data["event_id"],
                context=browser_context(request, data),
                marketing_consent=data["marketing_consent"],
                user_id=user_id,
                custom_data=data.get("custom_data") or {},
                fbclid=data.get("fbclid", ""),
            )
        )
        return Response(
            {"queued": result.queued, "reason": result.reason, "event_id": result.event_id},
            status=status.HTTP_202_ACCEPTED,
        )


class MarketingStateView(InjectedAPIView):
    """Sincroniza consentimento de marketing, sinais do Pixel e origem (UTMs) do jogador logado.

    Implementa POST; [IsAuthenticated]. Revogar o consentimento apaga os sinais guardados.
    """

    permission_classes = [IsAuthenticated]
    throttle_classes = (TrackingUserThrottle,)

    @extend_schema(
        tags=["Marketing"],
        request=MarketingStateSerializer,
        summary=gettext_lazy("Sincronizar consentimento e origem"),
        description=gettext_lazy(
            "Grava o consentimento de marketing, os cookies do Pixel e a primeira e a última origem (UTMs) da conta."
        ),
    )
    def post(self, request):
        serializer = MarketingStateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        state = self.resolve(SyncMarketingStateUseCase).execute(
            SyncMarketingStateInput(
                user_id=request.user.id,
                marketing_consent=data["marketing_consent"],
                context=browser_context(request, data),
                first_touch=_touch(data.get("first_touch")),
                last_touch=_touch(data.get("last_touch")),
                fbclid=data.get("fbclid", ""),
            )
        )
        return Response(state)
