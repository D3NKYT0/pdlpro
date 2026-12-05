from django.conf import settings
from django.db import models
from django.utils.translation import gettext_lazy as _

from common.models import BaseModel


class VoteSettings(BaseModel):
    """Configuração global do vote reward (linha única, ``pk=1`` lógico via ``get_solo``).

    Controla se o sistema está ligado, onde os itens são entregues, a trava por IP, o tempo
    limite das consultas, o combo de topsites e o ranking mensal.
    """

    class Delivery(models.TextChoices):
        """Destino dos itens ganhos no voto."""

        BAG = "bag", _("Bag do painel")
        CHARACTER = "character", _("Personagem no jogo")

    enabled = models.BooleanField(_("Ativo"), default=True)
    delivery_mode = models.CharField(_("Entrega"), max_length=16, choices=Delivery.choices, default=Delivery.BAG)
    ip_lock = models.BooleanField(_("Um resgate por IP"), default=True)
    check_timeout = models.PositiveSmallIntegerField(_("Tempo limite da consulta (s)"), default=8)
    combo_enabled = models.BooleanField(_("Combo ativo"), default=False)
    combo_window_hours = models.PositiveSmallIntegerField(_("Janela do combo (h)"), default=12)
    combo_rewards = models.JSONField(_("Recompensas do combo"), default=list, blank=True)
    ranking_enabled = models.BooleanField(_("Ranking mensal"), default=True)
    ranking_size = models.PositiveSmallIntegerField(_("Tamanho do ranking"), default=10)

    class Meta:
        verbose_name = _("Configuração de votos")
        verbose_name_plural = _("Configuração de votos")

    def __str__(self) -> str:
        return str(_("Configuração de votos"))

    @classmethod
    def get_solo(cls) -> VoteSettings:
        row = cls.objects.order_by("seq_id").first()
        return row or cls.objects.create()


class Topsite(BaseModel):
    """Topsite de votação configurado pela equipe.

    ``provider`` aponta para o catálogo em ``apps.vote.domain.topsites``; ``api_key`` fica selada
    com ``IFieldCipher``. ``vote_url``/``check_url`` vazios usam o modelo do provedor.
    """

    name = models.CharField(_("Nome"), max_length=80)
    provider = models.CharField(_("Provedor"), max_length=32)
    enabled = models.BooleanField(_("Ativo"), default=True)
    position = models.PositiveIntegerField(_("Ordem"), default=0)
    cooldown_hours = models.PositiveSmallIntegerField(_("Intervalo (h)"), default=12)
    banner_url = models.CharField(_("Banner"), max_length=500, blank=True, default="")
    vote_url = models.CharField(_("Link de voto"), max_length=500, blank=True, default="")
    check_url = models.CharField(_("URL de conferência"), max_length=500, blank=True, default="")
    success_pattern = models.CharField(_("Padrão de sucesso"), max_length=300, blank=True, default="")
    api_key_sealed = models.TextField(_("Chave de API (selada)"), blank=True, default="")
    server_id = models.CharField(_("ID do servidor"), max_length=120, blank=True, default="")
    username = models.CharField(_("Usuário no topsite"), max_length=120, blank=True, default="")
    rewards = models.JSONField(_("Recompensas"), default=list, blank=True)

    class Meta:
        verbose_name = _("Topsite")
        verbose_name_plural = _("Topsites")
        ordering = ["position", "name"]

    def __str__(self) -> str:
        return self.name


class VoteClaim(BaseModel):
    """Resgate de voto confirmado (``vote``) ou bônus por votar em todos (``combo``).

    ``rewards`` guarda o que foi efetivamente concedido após o sorteio; ``ip`` sustenta a trava
    por IP. ``topsite_name`` preserva o nome mesmo se o topsite for removido.
    """

    class Kind(models.TextChoices):
        """Tipo do resgate."""

        VOTE = "vote", _("Voto")
        COMBO = "combo", _("Combo")

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="vote_claims")
    topsite = models.ForeignKey(Topsite, on_delete=models.SET_NULL, null=True, blank=True, related_name="claims")
    topsite_name = models.CharField(_("Topsite"), max_length=80, blank=True, default="")
    kind = models.CharField(_("Tipo"), max_length=8, choices=Kind.choices, default=Kind.VOTE)
    ip = models.GenericIPAddressField(_("IP"), null=True, blank=True)
    rewards = models.JSONField(_("Recompensas"), default=list, blank=True)
    delivered_to = models.CharField(_("Entregue em"), max_length=80, blank=True, default="")

    class Meta:
        verbose_name = _("Resgate de voto")
        verbose_name_plural = _("Resgates de voto")
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["user", "topsite", "created_at"], name="pdl_vote_user_site"),
            models.Index(fields=["topsite", "ip", "created_at"], name="pdl_vote_site_ip"),
            models.Index(fields=["kind", "created_at"], name="pdl_vote_kind_time"),
        ]

    def __str__(self) -> str:
        return f"{self.user} · {self.topsite_name or self.kind}"
