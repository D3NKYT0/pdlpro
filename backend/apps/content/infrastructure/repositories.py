from __future__ import annotations

from uuid import UUID

from django.contrib.auth import get_user_model
from django.db.models import Q

from apps.content.domain.repositories import (
    IBannerAdminRepository,
    IBannerCatalogRepository,
    ICalendarAdminRepository,
    IContentCatalogRepository,
    IDenkynhoRepository,
    IDownloadAdminRepository,
    IFaqAdminRepository,
    INewsAdminRepository,
    IWikiAdminRepository,
)
from apps.content.infrastructure.models import (
    Banner,
    CalendarEvent,
    DenkynhoCareAction,
    DenkynhoProfile,
    DownloadLink,
    Faq,
    News,
    WikiPage,
)
from common.persistence.deletion import delete_unreferenced

User = get_user_model()


class DjangoNewsAdminRepository(INewsAdminRepository):
    """Adaptador Django de ``INewsAdminRepository`` para notícias do painel."""

    def list_all(self) -> list[News]:
        return list(News.objects.all().order_by("-published_at", "-created_at"))

    def get_by_id(self, news_id: UUID) -> News | None:
        return News.objects.filter(id=news_id).first()

    def slug_exists(self, slug: str, *, exclude_id: UUID | None = None) -> bool:
        qs = News.objects.filter(slug=slug)
        if exclude_id is not None:
            qs = qs.exclude(id=exclude_id)
        return qs.exists()

    def new(self, **fields) -> News:
        return News(**fields)

    def save(self, row: News) -> News:
        row.save()
        return row

    def delete(self, entry_id: UUID) -> bool:
        return delete_unreferenced(News, entry_id)


class DjangoCalendarAdminRepository(ICalendarAdminRepository):
    """Adaptador Django de ``ICalendarAdminRepository``."""

    def list_all(self) -> list[CalendarEvent]:
        return list(CalendarEvent.objects.all().order_by("starts_at", "title"))

    def get_by_id(self, event_id: UUID) -> CalendarEvent | None:
        return CalendarEvent.objects.filter(id=event_id).first()

    def new(self, **fields) -> CalendarEvent:
        return CalendarEvent(**fields)

    def save(self, row: CalendarEvent) -> CalendarEvent:
        row.save()
        return row

    def delete(self, event_id: UUID) -> bool:
        deleted, _ = CalendarEvent.objects.filter(id=event_id).delete()
        return bool(deleted)


class DjangoFaqAdminRepository(IFaqAdminRepository):
    """Adaptador Django de ``IFaqAdminRepository``."""

    def list_all(self) -> list[Faq]:
        return list(Faq.objects.all().order_by("order", "question"))

    def get_by_id(self, faq_id: UUID) -> Faq | None:
        return Faq.objects.filter(id=faq_id).first()

    def new(self, **fields) -> Faq:
        return Faq(**fields)

    def save(self, row: Faq) -> Faq:
        row.save()
        return row

    def delete(self, faq_id: UUID) -> bool:
        deleted, _ = Faq.objects.filter(id=faq_id).delete()
        return bool(deleted)


class DjangoWikiAdminRepository(IWikiAdminRepository):
    """Adaptador Django de ``IWikiAdminRepository``."""

    def list_all(self) -> list[WikiPage]:
        return list(WikiPage.objects.all().order_by("order", "title"))

    def get_by_id(self, page_id: UUID) -> WikiPage | None:
        return WikiPage.objects.filter(id=page_id).first()

    def slug_exists(self, slug: str, *, exclude_id: UUID | None = None) -> bool:
        qs = WikiPage.objects.filter(slug=slug)
        if exclude_id is not None:
            qs = qs.exclude(id=exclude_id)
        return qs.exists()

    def new(self, **fields) -> WikiPage:
        return WikiPage(**fields)

    def save(self, row: WikiPage) -> WikiPage:
        row.save()
        return row

    def delete(self, page_id: UUID) -> bool:
        deleted, _ = WikiPage.objects.filter(id=page_id).delete()
        return bool(deleted)


class DjangoDownloadAdminRepository(IDownloadAdminRepository):
    """Adaptador Django de ``IDownloadAdminRepository``."""

    def list_all(self) -> list[DownloadLink]:
        return list(DownloadLink.objects.all().order_by("order", "title"))

    def get_by_id(self, download_id: UUID) -> DownloadLink | None:
        return DownloadLink.objects.filter(id=download_id).first()

    def new(self, **fields) -> DownloadLink:
        return DownloadLink(**fields)

    def save(self, row: DownloadLink) -> DownloadLink:
        row.save()
        return row

    def delete(self, download_id: UUID) -> bool:
        deleted, _ = DownloadLink.objects.filter(id=download_id).delete()
        return bool(deleted)


class DjangoContentCatalogRepository(IContentCatalogRepository):
    """Adaptador Django do catálogo público CMS."""

    def list_published_news(self) -> list[News]:
        return list(News.objects.filter(is_published=True))

    def get_published_news_by_slug(self, slug: str) -> News | None:
        return News.objects.filter(slug=slug, is_published=True).first()

    def list_published_faq(
        self,
        *,
        audiences: list[str],
        assistant_only: bool | None = False,
    ) -> list[Faq]:
        rows = Faq.objects.filter(is_published=True, audience__in=audiences)
        if assistant_only is not None:
            rows = rows.filter(assistant_only=assistant_only)
        return list(rows)

    def list_published_downloads(self) -> list[DownloadLink]:
        return list(DownloadLink.objects.filter(is_published=True))

    def list_published_wiki(self) -> list[WikiPage]:
        return list(WikiPage.objects.filter(is_published=True))

    def get_published_wiki_by_slug(self, slug: str) -> WikiPage | None:
        return WikiPage.objects.filter(slug=slug, is_published=True).first()

    def search_published_wiki(self, query: str, *, language: str = "pt", limit: int = 30) -> list[WikiPage]:
        condition = Q()
        for field in ("title", "summary", "body"):
            if language in {"en", "es"}:
                translated = f"{field}_{language}"
                # Igual à exibição: tradução preenchida vale; vazia cai no texto base.
                condition |= Q(**{f"{translated}__icontains": query})
                condition |= Q(**{f"{field}__icontains": query}) & (
                    Q(**{translated: ""}) | Q(**{f"{translated}__regex": r"^\s*$"})
                )
            else:
                condition |= Q(**{f"{field}__icontains": query})
        return list(WikiPage.objects.filter(is_published=True).filter(condition)[:limit])

    def list_published_calendar(self) -> list[CalendarEvent]:
        return list(CalendarEvent.objects.filter(is_published=True))


class DjangoDenkynhoRepository(IDenkynhoRepository):
    """Adaptador Django de ``IDenkynhoRepository`` para perfil e cuidados do mascote."""

    def require_user(self, user_id: UUID):
        return User.objects.get(id=user_id)

    def get_locked_profile(self, user) -> DenkynhoProfile:
        DenkynhoProfile.objects.get_or_create(user=user)
        return DenkynhoProfile.objects.select_for_update().get(user=user)

    def find_care_action(self, profile, idempotency_key: UUID) -> DenkynhoCareAction | None:
        return DenkynhoCareAction.objects.filter(
            profile=profile,
            idempotency_key=idempotency_key,
        ).first()

    def create_care_action(
        self,
        profile,
        *,
        idempotency_key: UUID,
        action: str,
        xp_gained: int,
    ) -> DenkynhoCareAction:
        return DenkynhoCareAction.objects.create(
            profile=profile,
            idempotency_key=idempotency_key,
            action=action,
            xp_gained=xp_gained,
        )

    def get_preferences(self, account_id: UUID) -> dict[str, str]:
        user = User.objects.filter(id=account_id).only("pk").first()
        if user is None:
            return {"name": "", "detail": "balanced"}
        profile = (
            DenkynhoProfile.objects.filter(user=user).only("preferred_name", "detail").first()
        )
        if profile is None:
            return {"name": "", "detail": "balanced"}
        detail = profile.detail if profile.detail in {"brief", "balanced", "detailed"} else "balanced"
        return {"name": profile.preferred_name, "detail": detail}


class DjangoBannerAdminRepository(IBannerAdminRepository):
    """Adaptador Django de ``IBannerAdminRepository`` para banners do painel e admin."""

    def list_all(self) -> list[Banner]:
        return list(Banner.objects.all().order_by("order", "-created_at"))

    def get_by_id(self, banner_id: UUID) -> Banner | None:
        return Banner.objects.filter(id=banner_id).first()

    def new(self, **fields) -> Banner:
        return Banner(**fields)

    def save(self, row: Banner) -> Banner:
        row.save()
        return row

    def delete(self, banner_id: UUID) -> bool:
        deleted, _ = Banner.objects.filter(id=banner_id).delete()
        return deleted > 0


class DjangoBannerCatalogRepository(IBannerCatalogRepository):
    """Adaptador Django de ``IBannerCatalogRepository`` para consulta pública de banners."""

    def list_active_banners(self, location: str | None = None) -> list[Banner]:
        from django.utils import timezone

        now = timezone.now()
        qs = Banner.objects.filter(is_active=True)
        qs = qs.filter(
            Q(start_date__isnull=True) | Q(start_date__lte=now)
        ).filter(
            Q(end_date__isnull=True) | Q(end_date__gte=now)
        )
        if location:
            match_locations = [location, "all"]
            if location in ("landing", "coming_soon"):
                match_locations.append("landing_and_coming_soon")
            qs = qs.filter(target_location__in=match_locations)

        return list(qs.order_by("order", "-created_at"))

