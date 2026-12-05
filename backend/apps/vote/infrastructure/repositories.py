from __future__ import annotations

from datetime import datetime
from uuid import UUID

from django.contrib.auth import get_user_model
from django.db.models import Count, Max, Q

from apps.vote.domain.entities import TopsiteConfig, VoteClaimRecord, VoteSettingsData
from apps.vote.domain.repositories import IVoteRepository
from apps.vote.infrastructure.models import Topsite, VoteClaim, VoteSettings
from common.crypto import IFieldCipher

SETTINGS_FIELDS = (
    "enabled",
    "delivery_mode",
    "ip_lock",
    "check_timeout",
    "combo_enabled",
    "combo_window_hours",
    "combo_rewards",
    "ranking_enabled",
    "ranking_size",
)
TOPSITE_FIELDS = (
    "name",
    "provider",
    "enabled",
    "position",
    "cooldown_hours",
    "banner_url",
    "vote_url",
    "check_url",
    "success_pattern",
    "server_id",
    "username",
    "rewards",
)


class DjangoVoteRepository(IVoteRepository):
    """Adaptador Django de ``IVoteRepository``.

    Sela a chave de API com ``IFieldCipher`` e devolve DTOs do domínio. ``lock_user`` usa
    ``select_for_update`` e só serializa dentro da transação aberta pela unidade de trabalho.
    """

    def __init__(self, cipher: IFieldCipher) -> None:
        self._cipher = cipher

    # ------------------------------------------------------------------ mapeamento
    def _settings(self, row: VoteSettings) -> VoteSettingsData:
        return VoteSettingsData(**{name: getattr(row, name) for name in SETTINGS_FIELDS})

    def _topsite(self, row: Topsite) -> TopsiteConfig:
        api_key = ""
        if row.api_key_sealed:
            try:
                api_key = self._cipher.unseal_text(row.api_key_sealed)
            except Exception:  # noqa: BLE001 - chave rotacionada sem fallback: trate como ausente.
                api_key = ""
        return TopsiteConfig(
            id=row.id,
            api_key=api_key,
            **{name: getattr(row, name) for name in TOPSITE_FIELDS},
        )

    @staticmethod
    def _claim(row: VoteClaim) -> VoteClaimRecord:
        return VoteClaimRecord(
            id=row.id,
            kind=row.kind,
            topsite_id=row.topsite.id if row.topsite_id else None,
            topsite_name=row.topsite_name,
            rewards=list(row.rewards or []),
            delivered_to=row.delivered_to,
            created_at=row.created_at,
            ip=row.ip,
            username=getattr(row.user, "username", ""),
        )

    # ------------------------------------------------------------------ configuração
    def get_settings(self) -> VoteSettingsData:
        return self._settings(VoteSettings.get_solo())

    def save_settings(self, values: dict) -> VoteSettingsData:
        row = VoteSettings.get_solo()
        for name in SETTINGS_FIELDS:
            if name in values:
                setattr(row, name, values[name])
        row.save()
        return self._settings(row)

    def list_topsites(self, *, enabled_only: bool = False) -> list[TopsiteConfig]:
        rows = Topsite.objects.all()
        if enabled_only:
            rows = rows.filter(enabled=True)
        return [self._topsite(row) for row in rows.order_by("position", "name")]

    def get_topsite(self, topsite_id: UUID, *, enabled_only: bool = False) -> TopsiteConfig | None:
        rows = Topsite.objects.filter(id=topsite_id)
        if enabled_only:
            rows = rows.filter(enabled=True)
        row = rows.first()
        return self._topsite(row) if row else None

    def _apply(self, row: Topsite, values: dict) -> Topsite:
        for name in TOPSITE_FIELDS:
            if name in values:
                setattr(row, name, values[name])
        if "api_key" in values:
            row.api_key_sealed = self._cipher.seal_text(values["api_key"]) if values["api_key"] else ""
        row.save()
        return row

    def create_topsite(self, values: dict) -> TopsiteConfig:
        return self._topsite(self._apply(Topsite(), values))

    def update_topsite(self, topsite_id: UUID, values: dict) -> TopsiteConfig | None:
        row = Topsite.objects.filter(id=topsite_id).first()
        if row is None:
            return None
        return self._topsite(self._apply(row, values))

    def delete_topsite(self, topsite_id: UUID) -> bool:
        deleted, _ = Topsite.objects.filter(id=topsite_id).delete()
        return bool(deleted)

    # ------------------------------------------------------------------ resgates
    def lock_user(self, user_id: UUID):
        return get_user_model().objects.select_for_update().get(id=user_id)

    def last_claims_by_site(self, user_id: UUID) -> dict[str, datetime]:
        rows = (
            VoteClaim.objects.filter(user__id=user_id, kind=VoteClaim.Kind.VOTE, topsite__isnull=False)
            .values("topsite__id")
            .annotate(last=Max("created_at"))
        )
        return {str(row["topsite__id"]): row["last"] for row in rows}

    def last_ip_claim_at(self, topsite_id: UUID, ip: str, *, exclude_user_id: UUID) -> datetime | None:
        return (
            VoteClaim.objects.filter(topsite__id=topsite_id, ip=ip, kind=VoteClaim.Kind.VOTE)
            .exclude(user__id=exclude_user_id)
            .aggregate(last=Max("created_at"))["last"]
        )

    def claimed_sites_since(self, user_id: UUID, since: datetime) -> set[str]:
        rows = VoteClaim.objects.filter(
            user__id=user_id, kind=VoteClaim.Kind.VOTE, topsite__isnull=False, created_at__gte=since
        ).values_list("topsite__id", flat=True)
        return {str(value) for value in rows}

    def last_combo_at(self, user_id: UUID) -> datetime | None:
        return VoteClaim.objects.filter(user__id=user_id, kind=VoteClaim.Kind.COMBO).aggregate(
            last=Max("created_at")
        )["last"]

    def create_claim(self, user, *, kind, topsite_id, ip, rewards, delivered_to) -> VoteClaimRecord:
        topsite = Topsite.objects.filter(id=topsite_id).first() if topsite_id else None
        row = VoteClaim.objects.create(
            user=user,
            topsite=topsite,
            topsite_name=topsite.name if topsite else "",
            kind=kind,
            ip=ip or None,
            rewards=list(rewards),
            delivered_to=str(delivered_to)[:80],
        )
        return self._claim(row)

    def list_claims(self, user_id: UUID, *, limit: int = 20) -> list[VoteClaimRecord]:
        rows = VoteClaim.objects.filter(user__id=user_id).select_related("topsite", "user")[:limit]
        return [self._claim(row) for row in rows]

    def count_votes(self, user_id: UUID, *, since: datetime | None = None) -> int:
        rows = VoteClaim.objects.filter(user__id=user_id, kind=VoteClaim.Kind.VOTE)
        if since is not None:
            rows = rows.filter(created_at__gte=since)
        return rows.count()

    def ranking(self, since: datetime, *, limit: int = 10) -> list[dict]:
        rows = (
            VoteClaim.objects.filter(kind=VoteClaim.Kind.VOTE, created_at__gte=since)
            .values("user__username", "user__display_name")
            .annotate(votes=Count("seq_id"), last=Max("created_at"))
            .order_by("-votes", "last")[:limit]
        )
        return [
            {
                "position": index,
                "name": row["user__display_name"] or row["user__username"],
                "votes": row["votes"],
            }
            for index, row in enumerate(rows, start=1)
        ]

    def staff_overview(self, *, day_start: datetime, month_start: datetime) -> dict[str, dict]:
        rows = (
            VoteClaim.objects.filter(kind=VoteClaim.Kind.VOTE, topsite__isnull=False)
            .values("topsite__id")
            .annotate(
                total=Count("seq_id"),
                month=Count("seq_id", filter=Q(created_at__gte=month_start)),
                today=Count("seq_id", filter=Q(created_at__gte=day_start)),
            )
        )
        return {
            str(row["topsite__id"]): {"today": row["today"], "month": row["month"], "total": row["total"]}
            for row in rows
        }

    def list_recent_claims(self, *, limit: int = 50, query: str = "") -> list[VoteClaimRecord]:
        rows = VoteClaim.objects.select_related("topsite", "user")
        if query:
            rows = rows.filter(
                Q(user__username__icontains=query)
                | Q(topsite_name__icontains=query)
                | Q(delivered_to__icontains=query)
                | Q(ip__startswith=query)
            )
        return [self._claim(row) for row in rows[:limit]]
