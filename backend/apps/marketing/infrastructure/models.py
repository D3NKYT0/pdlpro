from django.conf import settings
from django.db import models
from django.utils.translation import gettext_lazy as _

from common.models import BaseModel


class MarketingProfile(BaseModel):
    """Consentimento de marketing, últimos sinais do navegador e atribuição de um usuário.

    ``fbp``/``fbc``/IP/user agent só existem enquanto o consentimento de marketing estiver
    ativo; são usados nos eventos que nascem no servidor (compra aprovada por webhook).
    ``first_touch``/``last_touch`` guardam UTMs e click IDs (primeira e última origem).
    """

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="marketing_profile",
        verbose_name=_("Usuário"),
    )
    marketing_consent = models.BooleanField(_("Consentimento de marketing"), default=False)
    consent_updated_at = models.DateTimeField(_("Consentimento atualizado em"), null=True, blank=True)
    fbp = models.CharField(max_length=120, blank=True, default="")
    fbc = models.CharField(max_length=600, blank=True, default="")
    client_ip = models.GenericIPAddressField(_("IP"), null=True, blank=True)
    user_agent = models.CharField(_("Navegador"), max_length=500, blank=True, default="")
    source_url = models.CharField(_("Última página"), max_length=500, blank=True, default="")
    first_touch = models.JSONField(_("Primeira origem"), default=dict, blank=True)
    last_touch = models.JSONField(_("Última origem"), default=dict, blank=True)

    class Meta:
        verbose_name = _("Perfil de marketing")
        verbose_name_plural = _("Perfis de marketing")

    def __str__(self) -> str:
        return str(self.user_id)


class ConversionEventOutbox(BaseModel):
    """Fila de saída da Conversions API: um registro por pixel + ``event_name`` + ``event_id``.

    ``payload`` já está no formato da Graph API, com dados pessoais em hash SHA-256. A fila
    permite reenviar falhas de rede e auditar o que foi entregue.
    """

    class Status(models.TextChoices):
        PENDING = "pending", _("Pendente")
        SENT = "sent", _("Enviado")
        FAILED = "failed", _("Falhou")

    pixel_id = models.CharField(_("Pixel"), max_length=20, db_index=True, default="")
    event_name = models.CharField(_("Evento"), max_length=50, db_index=True)
    event_id = models.CharField(_("ID do evento"), max_length=100)
    payload = models.JSONField(default=dict)
    status = models.CharField(
        _("Situação"), max_length=10, choices=Status.choices, default=Status.PENDING, db_index=True
    )
    attempts = models.PositiveSmallIntegerField(_("Tentativas"), default=0)
    last_error = models.CharField(_("Último erro"), max_length=500, blank=True, default="")
    sent_at = models.DateTimeField(_("Enviado em"), null=True, blank=True)
    # Reserva do envio: enquanto vale, nenhum outro worker pega o mesmo evento.
    locked_until = models.DateTimeField(_("Reservado até"), null=True, blank=True, db_index=True)
    claim_token = models.UUIDField(null=True, blank=True, db_index=True, editable=False)
    # Resposta da Meta ao lote em que o evento foi entregue.
    meta_events_received = models.PositiveIntegerField(_("Eventos recebidos pela Meta"), null=True, blank=True)
    meta_trace_id = models.CharField(_("fbtrace_id da Meta"), max_length=64, blank=True, default="")

    class Meta:
        verbose_name = _("Evento da Conversions API")
        verbose_name_plural = _("Eventos da Conversions API")
        constraints = [
            models.UniqueConstraint(
                fields=["pixel_id", "event_name", "event_id"], name="marketing_outbox_unique_event"
            ),
        ]

    def __str__(self) -> str:
        return f"{self.pixel_id} {self.event_name} {self.event_id}"
