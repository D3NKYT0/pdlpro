from django.contrib import admin

from apps.vote.models import Topsite, VoteClaim, VoteSettings
from common.admin import PDLModelAdmin


@admin.register(VoteSettings)
class VoteSettingsAdmin(PDLModelAdmin):
    """Configura a administração Django de ``VoteSettings``; a edição principal fica no painel staff."""

    list_display = ("enabled", "delivery_mode", "ip_lock", "combo_enabled", "ranking_enabled", "updated_at")


@admin.register(Topsite)
class TopsiteAdmin(PDLModelAdmin):
    """Configura a administração Django de ``Topsite``. A chave de API não é exibida nem editada aqui."""

    list_display = ("name", "provider", "enabled", "position", "cooldown_hours", "updated_at")
    list_filter = ("provider", "enabled")
    search_fields = ("name", "username", "server_id")
    exclude = ("api_key_sealed",)


@admin.register(VoteClaim)
class VoteClaimAdmin(PDLModelAdmin):
    """Configura a administração Django de ``VoteClaim`` (auditoria, somente leitura)."""

    list_display = ("user", "topsite_name", "kind", "ip", "delivered_to", "created_at")
    list_filter = ("kind", "topsite_name")
    search_fields = ("user__username", "topsite_name", "delivered_to")
    readonly_fields = ("user", "topsite", "topsite_name", "kind", "ip", "rewards", "delivered_to", "created_at")

    def has_add_permission(self, request):
        return False
