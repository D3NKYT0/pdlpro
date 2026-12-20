"""Cliente HTTP mínimo da Conversions API (biblioteca padrão, sem SDK).

``POST https://graph.facebook.com/<versão>/<pixel_id>/events`` com ``data[]``. O token vai no
corpo, nunca na URL, para não aparecer em logs de proxy.
"""

from __future__ import annotations

import json
import logging
from collections.abc import Sequence
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from apps.marketing.domain.entities import DeliveryResult, MetaConfig, MetaPixel
from apps.marketing.domain.repositories import IMetaConversionsGateway

logger = logging.getLogger(__name__)

GRAPH_HOST = "https://graph.facebook.com"
MAX_BODY_BYTES = 64 * 1024
# Erros da Graph API que voltam a funcionar sozinhos (limite de taxa, instabilidade).
RETRYABLE_ERROR_CODES = frozenset({1, 2, 4, 17, 341, 613})


def _error_summary(body: bytes) -> tuple[str, int | None]:
    try:
        error = json.loads(body.decode("utf-8", errors="replace")).get("error") or {}
    except (ValueError, AttributeError):
        return "invalid response", None
    code = error.get("code")
    message = str(error.get("error_user_msg") or error.get("message") or "error")[:300]
    return f"{code}: {message}", code if isinstance(code, int) else None


class UrllibMetaConversionsGateway(IMetaConversionsGateway):
    """Envia um lote de eventos e classifica a falha em transitória ou definitiva."""

    def send(self, config: MetaConfig, pixel: MetaPixel, events: Sequence[dict]) -> DeliveryResult:
        if not events:
            return DeliveryResult(ok=True)
        body: dict = {"data": list(events), "access_token": pixel.access_token}
        if config.test_event_code:
            body["test_event_code"] = config.test_event_code
        url = f"{GRAPH_HOST}/{config.api_version}/{pixel.pixel_id}/events"
        request = Request(
            url,
            data=json.dumps(body, separators=(",", ":")).encode("utf-8"),
            headers={"Content-Type": "application/json", "Accept": "application/json"},
            method="POST",
        )
        try:
            with urlopen(request, timeout=config.timeout) as response:
                raw = response.read(MAX_BODY_BYTES)
        except HTTPError as exc:
            raw = exc.read(MAX_BODY_BYTES) if exc.fp else b""
            summary, code = _error_summary(raw)
            retryable = exc.code >= 500 or exc.code == 429 or code in RETRYABLE_ERROR_CODES
            logger.warning(
                "Conversions API recusou o lote do pixel %s (HTTP %s): %s", pixel.pixel_id, exc.code, summary
            )
            return DeliveryResult(ok=False, error=f"HTTP {exc.code} {summary}", retryable=retryable)
        except (URLError, TimeoutError, OSError) as exc:
            logger.warning("Conversions API indisponível: %s", type(exc).__name__)
            return DeliveryResult(ok=False, error=type(exc).__name__, retryable=True)
        try:
            data = json.loads(raw.decode("utf-8", errors="replace"))
        except ValueError:
            return DeliveryResult(ok=False, error="invalid response", retryable=True)
        received = int(data.get("events_received") or 0) if isinstance(data, dict) else 0
        if received <= 0:
            return DeliveryResult(ok=False, error="events_received=0", retryable=True)
        return DeliveryResult(ok=True, events_received=received)
