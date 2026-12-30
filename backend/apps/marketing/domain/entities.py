"""Objetos de dados do rastreamento de conversões (Meta Pixel + Conversions API).

Sem Django: estes tipos descrevem o evento, o contexto do navegador, a identidade do jogador
e a atribuição de campanha. A normalização e o hash ficam em ``hashing.py``.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any
from uuid import UUID

# Eventos que o navegador pode pedir ao servidor para repetir via Conversions API.
# ``Purchase`` e ``GameAccountCreated`` ficam de fora: só o servidor os origina, com valor real.
BROWSER_EVENTS: frozenset[str] = frozenset(
    {
        "PageView",
        "ViewContent",
        "CompleteRegistration",
        "Login",
        "InitiateCheckout",
        "DownloadClient",
        "Vote",
        "Lead",
        "Contact",
        # Permanência (tempo ativo no site), um de cada por sessão do navegador.
        "Engaged30s",
        "Engaged60s",
        "Engaged120s",
        "Engaged180s",
        "QualifiedVisitor",
        "ReturningVisitor",
    }
)

# Eventos originados no servidor (ganchos do core).
SERVER_EVENTS: frozenset[str] = frozenset({"Purchase", "GameAccountCreated"})

# Chaves aceitas em ``custom_data`` vindas do navegador. Valores numéricos/curtos apenas.
BROWSER_CUSTOM_DATA_KEYS: frozenset[str] = frozenset(
    {
        "value",
        "currency",
        "content_name",
        "content_category",
        "content_ids",
        "content_type",
        "method",
        "engaged_seconds",
        "page_count",
    }
)

# Chaves numéricas inteiras e o maior valor aceito (segundos ativos, páginas da sessão).
BROWSER_INT_KEYS: dict[str, int] = {"engaged_seconds": 86_400, "page_count": 1_000}

# Tentativas de envio antes de um evento ser marcado como falha definitiva.
MAX_DELIVERY_ATTEMPTS = 5

ATTRIBUTION_FIELDS: tuple[str, ...] = (
    "utm_source",
    "utm_medium",
    "utm_campaign",
    "utm_content",
    "utm_term",
    "fbclid",
    "gclid",
    "ttclid",
    "referrer",
    "landing_path",
)


@dataclass(frozen=True, slots=True)
class MetaPixel:
    """Um pixel de destino da Conversions API e o token que pode escrever nele."""

    pixel_id: str
    access_token: str


@dataclass(frozen=True, slots=True)
class MetaConfig:
    """Configuração efetiva da Conversions API.

    ``pixels`` lista todos os destinos: cada evento é entregue a cada pixel, com o mesmo
    ``event_id``. Serve para um pixel novo receber o mesmo volume que um pixel já treinado.
    ``enabled`` exige ao menos um pixel com token.
    """

    pixels: tuple[MetaPixel, ...] = ()
    test_event_code: str = ""
    api_version: str = "v26.0"
    timeout: float = 5.0

    @property
    def enabled(self) -> bool:
        return bool(self.pixels)

    @property
    def pixel_ids(self) -> tuple[str, ...]:
        return tuple(pixel.pixel_id for pixel in self.pixels)

    def pixel(self, pixel_id: str) -> MetaPixel | None:
        return next((pixel for pixel in self.pixels if pixel.pixel_id == pixel_id), None)


@dataclass(frozen=True, slots=True)
class BrowserContext:
    """Sinais do navegador que a Meta usa para casar o evento com uma pessoa.

    ``fbp``/``fbc`` são os cookies first-party do Pixel; IP e user agent vêm da requisição.
    Nada aqui é enviado em hash: a Meta exige esses campos em claro.
    """

    ip: str = ""
    user_agent: str = ""
    fbp: str = ""
    fbc: str = ""
    source_url: str = ""


@dataclass(frozen=True, slots=True)
class UserIdentity:
    """Dados do jogador para Advanced Matching. Normalizados e com hash antes do envio."""

    external_id: str
    email: str = ""
    first_name: str = ""
    last_name: str = ""
    country: str = ""


@dataclass(frozen=True, slots=True)
class AttributionTouch:
    """Origem de uma visita: UTMs, click IDs, referrer e página de entrada."""

    utm_source: str = ""
    utm_medium: str = ""
    utm_campaign: str = ""
    utm_content: str = ""
    utm_term: str = ""
    fbclid: str = ""
    gclid: str = ""
    ttclid: str = ""
    referrer: str = ""
    landing_path: str = ""
    captured_at: datetime | None = None

    def is_empty(self) -> bool:
        return not any(getattr(self, name) for name in ATTRIBUTION_FIELDS)

    def as_dict(self) -> dict[str, Any]:
        data: dict[str, Any] = {name: getattr(self, name) for name in ATTRIBUTION_FIELDS}
        data["captured_at"] = self.captured_at.isoformat() if self.captured_at else None
        return data


@dataclass(frozen=True, slots=True)
class MarketingProfile:
    """Estado de marketing de um usuário: consentimento, sinais do navegador e atribuição.

    Os eventos originados no servidor (compra, conta de jogo) só usam estes dados quando
    ``marketing_consent`` é verdadeiro.
    """

    user_id: UUID
    marketing_consent: bool = False
    context: BrowserContext = field(default_factory=BrowserContext)
    first_touch: AttributionTouch | None = None
    last_touch: AttributionTouch | None = None


@dataclass(frozen=True, slots=True)
class ConversionEvent:
    """Evento pronto para a fila: ``user_data`` já normalizado e com hash."""

    event_name: str
    event_id: str
    event_time: int
    action_source: str
    event_source_url: str
    user_data: dict[str, Any]
    custom_data: dict[str, Any]

    def to_meta_payload(self) -> dict[str, Any]:
        """Formato do item ``data[]`` aceito por ``POST /{pixel_id}/events``."""

        payload: dict[str, Any] = {
            "event_name": self.event_name,
            "event_time": self.event_time,
            "event_id": self.event_id,
            "action_source": self.action_source,
            "user_data": self.user_data,
        }
        if self.event_source_url:
            payload["event_source_url"] = self.event_source_url
        if self.custom_data:
            payload["custom_data"] = self.custom_data
        return payload


@dataclass(frozen=True, slots=True)
class QueuedConversion:
    """Evento persistido na fila de saída para um pixel, com as tentativas já feitas."""

    id: UUID
    payload: dict[str, Any]
    attempts: int = 0
    pixel_id: str = ""


@dataclass(frozen=True, slots=True)
class DeliveryResult:
    """Resposta da Conversions API para um lote."""

    ok: bool
    events_received: int = 0
    error: str = ""
    retryable: bool = True
    # ``fbtrace_id`` devolvido pela Meta: identifica o pedido para o suporte da Meta.
    trace_id: str = ""


@dataclass(frozen=True, slots=True)
class TrackResult:
    """Resultado do registro de um evento: enfileirado ou ignorado com o motivo."""

    queued: bool
    reason: str = ""
    event_id: str = ""
