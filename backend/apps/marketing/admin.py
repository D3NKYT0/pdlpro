from django.contrib import admin

from apps.marketing.models import ConversionEventOutbox, MarketingProfile
from common.admin import PDLModelAdmin


@admin.register(MarketingProfile)
class MarketingProfileAdmin(PDLModelAdmin):
    """Consulta de consentimento e atribuição (UTMs) por jogador; somente leitura."""

    list_display = ("user", "marketing_consent", "consent_updated_at", "updated_at")
    list_filter = ("marketing_consent",)
    search_fields = ("user__username", "user__email")
    readonly_fields = (
        "user",
        "marketing_consent",
        "consent_updated_at",
        "fbp",
        "fbc",
        "client_ip",
        "user_agent",
        "source_url",
        "first_touch",
        "last_touch",
    )

    def has_add_permission(self, request):
        return False


@admin.register(ConversionEventOutbox)
class ConversionEventOutboxAdmin(PDLModelAdmin):
    """Auditoria da fila da Conversions API: o que foi enviado, o que falhou e por quê."""

    list_display = (
        "pixel_id",
        "event_name",
        "event_id",
        "status",
        "attempts",
        "meta_events_received",
        "meta_trace_id",
        "last_error",
        "created_at",
        "sent_at",
    )
    list_filter = ("status", "event_name", "pixel_id")
    search_fields = ("event_id", "meta_trace_id")
    readonly_fields = (
        "pixel_id",
        "event_name",
        "event_id",
        "payload",
        "status",
        "attempts",
        "meta_events_received",
        "meta_trace_id",
        "last_error",
        "sent_at",
    )

    def has_add_permission(self, request):
        return False
