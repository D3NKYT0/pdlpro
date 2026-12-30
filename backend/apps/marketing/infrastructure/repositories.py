"""Adaptadores Django das portas de marketing (perfil, identidade, fila e configuração)."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime, timedelta
from uuid import UUID, uuid4

from django.conf import settings
from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.db.models import F, Q
from django.utils import timezone

from apps.marketing.domain.entities import (
    ATTRIBUTION_FIELDS,
    MAX_DELIVERY_ATTEMPTS,
    AttributionTouch,
    BrowserContext,
    ConversionEvent,
    MarketingProfile,
    MetaConfig,
    QueuedConversion,
    UserIdentity,
)
from apps.marketing.domain.pixels import pair_pixels
from apps.marketing.domain.repositories import (
    IConversionOutbox,
    IIdentityReader,
    IMarketingProfileRepository,
    IMetaSettings,
)
from apps.marketing.infrastructure.models import ConversionEventOutbox
from apps.marketing.infrastructure.models import (
    MarketingProfile as MarketingProfileModel,
)

DEFAULT_API_VERSION = "v26.0"


def _text(name: str) -> str:
    return str(getattr(settings, name, "") or "").strip()


class DjangoMetaSettings(IMetaSettings):
    """Lê ``VITE_META_PIXEL_ID``, ``META_CAPI_ACCESS_TOKEN`` e ``META_CAPI_TEST_EVENT_CODE``.

    Os dois primeiros aceitam vários valores separados por vírgula: um token para todos os
    pixels ou um token por pixel, na mesma ordem. Os valores salvos em Admin → Integrações →
    Analytics sobrepõem o ``.env`` em tempo de execução, por isso a leitura é feita a cada chamada.
    """

    def config(self) -> MetaConfig:
        try:
            timeout = float(getattr(settings, "META_CAPI_TIMEOUT", 5) or 5)
        except (TypeError, ValueError):
            timeout = 5.0
        pixels, _error = pair_pixels(_text("VITE_META_PIXEL_ID"), _text("META_CAPI_ACCESS_TOKEN"))
        return MetaConfig(
            pixels=pixels,
            test_event_code=_text("META_CAPI_TEST_EVENT_CODE"),
            api_version=_text("META_GRAPH_API_VERSION") or DEFAULT_API_VERSION,
            timeout=min(max(timeout, 1.0), 30.0),
        )


class DjangoIdentityReader(IIdentityReader):
    """Lê e-mail, nome e país do usuário ativo para o Advanced Matching."""

    def get_identity(self, user_id: UUID) -> UserIdentity | None:
        row = (
            get_user_model()
            .objects.filter(id=user_id, is_active=True)
            .values("id", "email", "first_name", "last_name", "country")
            .first()
        )
        if row is None:
            return None
        return UserIdentity(
            external_id=str(row["id"]),
            email=row["email"] or "",
            first_name=row["first_name"] or "",
            last_name=row["last_name"] or "",
            country=row["country"] or "",
        )


def _touch_from_json(data: dict | None) -> AttributionTouch | None:
    if not data:
        return None
    captured = data.get("captured_at")
    try:
        captured_at = datetime.fromisoformat(captured) if captured else None
    except ValueError:
        captured_at = None
    return AttributionTouch(
        **{name: str(data.get(name) or "") for name in ATTRIBUTION_FIELDS},
        captured_at=captured_at,
    )


class DjangoMarketingProfileRepository(IMarketingProfileRepository):
    """Um ``MarketingProfile`` por usuário, criado na primeira gravação."""

    def get(self, user_id: UUID) -> MarketingProfile | None:
        row = MarketingProfileModel.objects.filter(user__id=user_id).first()
        if row is None:
            return None
        return MarketingProfile(
            user_id=user_id,
            marketing_consent=row.marketing_consent,
            context=BrowserContext(
                ip=row.client_ip or "",
                user_agent=row.user_agent,
                fbp=row.fbp,
                fbc=row.fbc,
                source_url=row.source_url,
            ),
            first_touch=_touch_from_json(row.first_touch),
            last_touch=_touch_from_json(row.last_touch),
        )

    def _row(self, user_id: UUID) -> MarketingProfileModel | None:
        user = get_user_model().objects.filter(id=user_id).only("pk").first()
        if user is None:
            return None
        row, _created = MarketingProfileModel.objects.select_for_update().get_or_create(user=user)
        return row

    def save_context(self, user_id: UUID, *, consent: bool, context: BrowserContext) -> None:
        row = self._row(user_id)
        if row is None:
            return
        if row.marketing_consent != consent or row.consent_updated_at is None:
            row.consent_updated_at = timezone.now()
        row.marketing_consent = consent
        if consent:
            # Mantém o último valor conhecido quando o navegador não mandou um sinal novo.
            row.fbp = context.fbp[:120] or row.fbp
            row.fbc = context.fbc[:600] or row.fbc
            row.client_ip = context.ip or row.client_ip
            row.user_agent = context.user_agent[:500] or row.user_agent
            row.source_url = context.source_url[:500] or row.source_url
        else:
            row.fbp = row.fbc = row.user_agent = row.source_url = ""
            row.client_ip = None
        row.save()

    def save_attribution(
        self, user_id: UUID, *, first_touch: AttributionTouch | None, last_touch: AttributionTouch
    ) -> None:
        row = self._row(user_id)
        if row is None:
            return
        if first_touch is not None and not row.first_touch:
            row.first_touch = first_touch.as_dict()
        row.last_touch = last_touch.as_dict()
        row.save(update_fields=["first_touch", "last_touch", "updated_at"])


def _claim_lease() -> timedelta:
    """Tempo da reserva: folga larga sobre o timeout do pedido à Meta."""

    timeout = float(getattr(settings, "META_CAPI_TIMEOUT", 5.0) or 5.0)
    return timedelta(seconds=max(60.0, timeout * 6))


class DjangoConversionOutbox(IConversionOutbox):
    """Fila em ``ConversionEventOutbox``; a restrição única impede o mesmo evento duas vezes por pixel."""

    def enqueue(self, event: ConversionEvent, pixel_ids: Sequence[str]) -> bool:
        payload = event.to_meta_payload()
        existing = set(
            ConversionEventOutbox.objects.filter(
                pixel_id__in=list(pixel_ids), event_name=event.event_name, event_id=event.event_id
            ).values_list("pixel_id", flat=True)
        )
        created = False
        for pixel_id in pixel_ids:
            if pixel_id in existing:
                continue
            try:
                with transaction.atomic():
                    ConversionEventOutbox.objects.create(
                        pixel_id=pixel_id,
                        event_name=event.event_name,
                        event_id=event.event_id,
                        payload=payload,
                    )
            except IntegrityError:
                continue
            created = True
        return created

    def claim_pending(self, limit: int, max_attempts: int) -> list[QueuedConversion]:
        """Reserva um lote para este envio.

        O gunicorn roda vários workers, cada um com a sua thread de envio (e o beat do Celery
        pode rodar junto). A reserva (``claim_token`` + ``locked_until``) impede que dois envios
        peguem o mesmo evento enquanto o primeiro ainda espera a resposta da Meta. O ``UPDATE``
        condicional garante isso também no SQLite, que ignora ``skip_locked``. Se o processo
        morrer no meio, a reserva vence e o evento volta para a fila.
        """

        now = timezone.now()
        token = uuid4()
        free = Q(locked_until__isnull=True) | Q(locked_until__lte=now)
        with transaction.atomic():
            candidates = list(
                ConversionEventOutbox.objects.select_for_update(skip_locked=True)
                .filter(free, status=ConversionEventOutbox.Status.PENDING, attempts__lt=max_attempts)
                .order_by("seq_id")
                .values_list("seq_id", flat=True)[:limit]
            )
            if candidates:
                ConversionEventOutbox.objects.filter(
                    free, seq_id__in=candidates, status=ConversionEventOutbox.Status.PENDING
                ).update(attempts=F("attempts") + 1, locked_until=now + _claim_lease(), claim_token=token)
        if not candidates:
            return []
        rows = ConversionEventOutbox.objects.filter(claim_token=token).order_by("seq_id")
        return [
            QueuedConversion(id=row.id, payload=row.payload, attempts=row.attempts, pixel_id=row.pixel_id)
            for row in rows
        ]

    def mark_sent(self, ids: Sequence[UUID], *, events_received: int = 0, trace_id: str = "") -> None:
        ConversionEventOutbox.objects.filter(id__in=list(ids)).update(
            status=ConversionEventOutbox.Status.SENT,
            sent_at=timezone.now(),
            last_error="",
            meta_events_received=events_received or None,
            meta_trace_id=(trace_id or "")[:64],
            locked_until=None,
            claim_token=None,
        )

    def mark_failed(self, ids: Sequence[UUID], error: str, *, final: bool) -> None:
        fields: dict[str, object] = {"last_error": (error or "")[:500], "locked_until": None, "claim_token": None}
        queryset = ConversionEventOutbox.objects.filter(id__in=list(ids))
        if final:
            fields["status"] = ConversionEventOutbox.Status.FAILED
        queryset.update(**fields)
        if not final:
            queryset.filter(attempts__gte=MAX_DELIVERY_ATTEMPTS).update(status=ConversionEventOutbox.Status.FAILED)

    def purge_sent(self, older_than_days: int) -> int:
        cutoff = timezone.now() - timedelta(days=older_than_days)
        deleted, _ = ConversionEventOutbox.objects.filter(
            status=ConversionEventOutbox.Status.SENT, sent_at__lt=cutoff
        ).delete()
        return deleted
