from decimal import Decimal

from django.conf import settings
from django.db import models
from django.utils.translation import gettext_lazy as _

from common.models import BaseModel


class GameConfig(BaseModel):
    """Ativação e parâmetros específicos de um jogo identificado por código. Herda BaseModel: use
    ``id`` (UUID) nas APIs; ``pk``/``seq_id`` são internos. Use os serviços de aplicação para
    operações de negócio, mantendo neste modelo as regras de persistência e os relacionamentos.
    """

    code = models.CharField(max_length=40, unique=True)
    name = models.CharField(max_length=80)
    active = models.BooleanField(default=True)
    settings = models.JSONField(default=dict, blank=True)

    class Meta:
        verbose_name=_("Configuração de jogo")
        verbose_name_plural=_("Configurações de jogos")


class Prize(BaseModel):
    """Prêmio da roleta com peso de sorteio, raridade e item de entrega. Herda BaseModel: use
    ``id`` (UUID) nas APIs; ``pk``/``seq_id`` são internos. Use os serviços de aplicação para
    operações de negócio, mantendo neste modelo as regras de persistência e os relacionamentos.
    """

    name = models.CharField(max_length=120)
    item_id = models.PositiveIntegerField(default=0)
    enchant = models.PositiveIntegerField(default=0)
    quantity = models.PositiveIntegerField(default=1)
    weight = models.PositiveIntegerField(default=1)
    rarity = models.CharField(max_length=20, default="comum")
    active = models.BooleanField(default=True)

    class Meta:
        verbose_name=_("Prêmio da roleta")
        verbose_name_plural=_("Prêmios da roleta")


class SpinHistory(BaseModel):
    """Histórico dos giros da roleta e seus resultados.

    Relaciona os registros por ``user``, ``prize``. Herda BaseModel: use ``id`` (UUID) nas APIs;
    ``pk``/``seq_id`` são internos. Use os serviços de aplicação para operações de negócio,
    mantendo neste modelo as regras de persistência e os relacionamentos.
    """

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="spins")
    prize = models.ForeignKey(Prize, on_delete=models.SET_NULL, null=True, blank=True)
    failed = models.BooleanField(default=False)
    seed = models.BigIntegerField(default=0)

    class Meta:
        verbose_name=_("Giro da roleta")
        verbose_name_plural=_("Giros da roleta")


class Bag(BaseModel):
    """Bolsa de prêmios do jogador antes da transferência para um inventário do painel.

    Relaciona os registros por ``user``. Herda BaseModel: use ``id`` (UUID) nas APIs;
    ``pk``/``seq_id`` são internos. Use os serviços de aplicação para operações de negócio,
    mantendo neste modelo as regras de persistência e os relacionamentos.
    """

    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="game_bag")

    class Meta:
        verbose_name=_("Bag")
        verbose_name_plural=_("Bags")


class BagItem(BaseModel):
    """Pilha da bag identificada pelo item, pelo encantamento e pelos modificadores.

    Relaciona os registros por ``bag``. Herda BaseModel: use ``id`` (UUID) nas APIs;
    ``pk``/``seq_id`` são internos. Use os serviços de aplicação para operações de negócio,
    mantendo neste modelo as regras de persistência e os relacionamentos.
    """

    bag = models.ForeignKey(Bag, on_delete=models.CASCADE, related_name="items")
    item_id = models.PositiveIntegerField()
    item_name = models.CharField(max_length=120)
    quantity = models.PositiveIntegerField(default=1)
    enchant = models.PositiveIntegerField(default=0)
    modifiers = models.JSONField(default=dict, blank=True)

    class Meta:
        verbose_name=_("Item da bag")
        unique_together = ("bag", "item_id", "enchant", "modifiers")


class DailyBonusClaim(BaseModel):
    """Registro do resgate diário do usuário usado para impedir repetição na mesma data.

    Relaciona os registros por ``user``. Herda BaseModel: use ``id`` (UUID) nas APIs;
    ``pk``/``seq_id`` são internos. Use os serviços de aplicação para operações de negócio,
    mantendo neste modelo as regras de persistência e os relacionamentos.
    """

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="daily_bonus_claims")
    claimed_on = models.DateField()
    amount = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))

    class Meta:
        verbose_name=_("Resgate de bônus diário")
        unique_together = ("user", "claimed_on")


class CatalogItem(BaseModel):
    """Item do catálogo de recompensas usado para compor caixas e prêmios. Herda BaseModel: use
    ``id`` (UUID) nas APIs; ``pk``/``seq_id`` são internos. Use os serviços de aplicação para
    operações de negócio, mantendo neste modelo as regras de persistência e os relacionamentos.
    """

    name = models.CharField(max_length=120)
    item_id = models.PositiveIntegerField()
    enchant = models.PositiveIntegerField(default=0)
    quantity = models.PositiveIntegerField(default=1)
    rarity = models.CharField(max_length=20, default="common")
    weight = models.PositiveIntegerField(default=10)
    active = models.BooleanField(default=True)

    class Meta:
        verbose_name=_("Item de catálogo")
        verbose_name_plural=_("Itens de catálogo")

    def __str__(self) -> str:
        return f"{self.name} +{self.enchant}"


class BoxType(BaseModel):
    """Definição comercial de uma caixa e das regras de composição de seus prêmios.

    Relaciona os registros por ``items``. Herda BaseModel: use ``id`` (UUID) nas APIs;
    ``pk``/``seq_id`` são internos. Use os serviços de aplicação para operações de negócio,
    mantendo neste modelo as regras de persistência e os relacionamentos.
    """

    name = models.CharField(max_length=100)
    price = models.DecimalField(max_digits=12, decimal_places=2)
    boosters_amount = models.PositiveIntegerField(default=20)
    active = models.BooleanField(default=True)
    items = models.ManyToManyField(CatalogItem, blank=True, related_name="box_types")

    class Meta:
        verbose_name=_("Tipo de caixa")
        verbose_name_plural=_("Tipos de caixa")

    def __str__(self) -> str:
        return self.name


class Box(BaseModel):
    """Caixa pertencente ao jogador com slots de recompensa ainda disponíveis.

    Relaciona os registros por ``user``, ``box_type``. Herda BaseModel: use ``id`` (UUID) nas
    APIs; ``pk``/``seq_id`` são internos. Use os serviços de aplicação para operações de
    negócio, mantendo neste modelo as regras de persistência e os relacionamentos.
    """

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="game_boxes")
    box_type = models.ForeignKey(BoxType, on_delete=models.CASCADE, related_name="boxes")

    class Meta:
        verbose_name=_("Caixa")
        verbose_name_plural=_("Caixas")


class BoxSlot(BaseModel):
    """Prêmio de uma caixa individual e indicação de que já foi aberto.

    Relaciona os registros por ``box``. Herda BaseModel: use ``id`` (UUID) nas APIs;
    ``pk``/``seq_id`` são internos. Use os serviços de aplicação para operações de negócio,
    mantendo neste modelo as regras de persistência e os relacionamentos.
    """

    box = models.ForeignKey(Box, on_delete=models.CASCADE, related_name="slots")
    item_id = models.PositiveIntegerField()
    item_name = models.CharField(max_length=120)
    enchant = models.PositiveIntegerField(default=0)
    quantity = models.PositiveIntegerField(default=1)
    rarity = models.CharField(max_length=20, default="common")
    probability = models.PositiveIntegerField(default=1)
    opened = models.BooleanField(default=False)

    class Meta:
        verbose_name=_("Booster da caixa")


class DiceHistory(BaseModel):
    """Histórico de apostas, resultados e pagamentos do jogo de dados.

    Relaciona os registros por ``user``. Herda BaseModel: use ``id`` (UUID) nas APIs;
    ``pk``/``seq_id`` são internos. Use os serviços de aplicação para operações de negócio,
    mantendo neste modelo as regras de persistência e os relacionamentos.
    """

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="dice_plays")
    bet_type = models.CharField(max_length=20)
    bet_amount = models.PositiveIntegerField()
    roll = models.PositiveIntegerField()
    won = models.BooleanField(default=False)
    payout = models.PositiveIntegerField(default=0)

    class Meta:
        verbose_name=_("Jogada de dados")


class SlotHistory(BaseModel):
    """Histórico de rodadas e resultados do jogo de slots.

    Relaciona os registros por ``user``. Herda BaseModel: use ``id`` (UUID) nas APIs;
    ``pk``/``seq_id`` são internos. Use os serviços de aplicação para operações de negócio,
    mantendo neste modelo as regras de persistência e os relacionamentos.
    """

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="slot_plays")
    reels = models.JSONField(default=list)
    won = models.BooleanField(default=False)
    payout = models.PositiveIntegerField(default=0)

    class Meta:
        verbose_name=_("Giro de slots")


class FishingRod(BaseModel):
    """Nível e experiência da vara de pesca do jogador.

    Relaciona os registros por ``user``. Herda BaseModel: use ``id`` (UUID) nas APIs;
    ``pk``/``seq_id`` são internos. Use os serviços de aplicação para operações de negócio,
    mantendo neste modelo as regras de persistência e os relacionamentos.
    """

    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="fishing_rod")
    level = models.PositiveIntegerField(default=1)
    xp = models.PositiveIntegerField(default=0)

    class Meta:
        verbose_name=_("Vara de pesca")


class Fish(BaseModel):
    """Espécie disponível no minigame de pesca e seus requisitos e recompensas. Herda BaseModel:
    use ``id`` (UUID) nas APIs; ``pk``/``seq_id`` são internos. Use os serviços de aplicação
    para operações de negócio, mantendo neste modelo as regras de persistência e os
    relacionamentos.
    """

    name = models.CharField(max_length=80)
    name_en = models.CharField(_("Nome (EN)"), max_length=80, blank=True)
    name_es = models.CharField(_("Nome (ES)"), max_length=80, blank=True)
    rarity = models.CharField(max_length=20, default="common")
    min_rod_level = models.PositiveIntegerField(default=1)
    weight = models.PositiveIntegerField(default=10)
    xp_reward = models.PositiveIntegerField(default=10)
    fichas_reward = models.PositiveIntegerField(default=0)
    item_id = models.PositiveIntegerField(default=0)
    item_name = models.CharField(max_length=120, blank=True)
    enchant = models.PositiveIntegerField(default=0)
    quantity = models.PositiveIntegerField(default=1)
    active = models.BooleanField(default=True)

    class Meta:
        verbose_name=_("Peixe")


class FishingCatch(BaseModel):
    """Registro de uma tentativa de pesca e do peixe capturado quando houver.

    Relaciona os registros por ``user``, ``fish``. Herda BaseModel: use ``id`` (UUID) nas APIs;
    ``pk``/``seq_id`` são internos. Use os serviços de aplicação para operações de negócio,
    mantendo neste modelo as regras de persistência e os relacionamentos.
    """

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="fishing_catches")
    fish = models.ForeignKey(Fish, on_delete=models.SET_NULL, null=True, blank=True)
    success = models.BooleanField(default=False)
    rod_level = models.PositiveIntegerField(default=1)

    class Meta:
        verbose_name=_("Pescaria")


class EconomyWeapon(BaseModel):
    """Arma do jogador no minigame de economia, com nível e fragmentos de evolução.

    Relaciona os registros por ``user``. Herda BaseModel: use ``id`` (UUID) nas APIs;
    ``pk``/``seq_id`` são internos. Use os serviços de aplicação para operações de negócio,
    mantendo neste modelo as regras de persistência e os relacionamentos.
    """

    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="economy_weapon")
    level = models.PositiveIntegerField(default=0)
    fragments = models.PositiveIntegerField(default=0)

    class Meta:
        verbose_name=_("Arma da economia")


class Monster(BaseModel):
    """Adversário configurado para combate, com disponibilidade e estado de derrota. Herda
    BaseModel: use ``id`` (UUID) nas APIs; ``pk``/``seq_id`` são internos. Use os serviços de
    aplicação para operações de negócio, mantendo neste modelo as regras de persistência e os
    relacionamentos.
    """

    name = models.CharField(max_length=80)
    level = models.PositiveIntegerField(default=1)
    required_weapon_level = models.PositiveIntegerField(default=0)
    fragment_reward = models.PositiveIntegerField(default=3)
    hp = models.PositiveIntegerField(default=40)
    attack = models.PositiveIntegerField(default=8)
    defense = models.PositiveIntegerField(default=2)
    respawn_seconds = models.PositiveIntegerField(default=30)
    defeated_at = models.DateTimeField(null=True, blank=True)
    is_boss = models.BooleanField(
        default=False,
        verbose_name=_("Chefe da arena"),
        help_text=_("A vitória contra o chefe entrega o prêmio e zera a arma no máximo."),
    )
    active = models.BooleanField(default=True)

    class Meta:
        verbose_name=_("Monstro")


class EconomyBossDuel(BaseModel):
    """Duelo persistido do chefe da arena, com HP e totais de crítico/dano.

    Relaciona os registros por ``user``, ``monster``. Herda BaseModel: use ``id`` (UUID) nas
    APIs; ``pk``/``seq_id`` são internos. Use os serviços de aplicação para operações de
    negócio, mantendo neste modelo as regras de persistência e os relacionamentos.
    """

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="economy_boss_duel",
    )
    monster = models.ForeignKey(Monster, on_delete=models.CASCADE, related_name="boss_duels")
    player_hp = models.PositiveIntegerField(default=0)
    player_max_hp = models.PositiveIntegerField(default=0)
    boss_hp = models.PositiveIntegerField(default=0)
    boss_max_hp = models.PositiveIntegerField(default=0)
    round = models.PositiveIntegerField(default=0)
    player_crits = models.PositiveIntegerField(default=0)
    boss_crits = models.PositiveIntegerField(default=0)
    player_damage = models.PositiveIntegerField(default=0)
    boss_damage = models.PositiveIntegerField(default=0)

    class Meta:
        verbose_name = _("Duelo do chefe")
        verbose_name_plural = _("Duelos do chefe")
        ordering = ["-created_at"]


class EconomyFightLog(BaseModel):
    """Resultado de combate e recompensas obtidas no minigame de economia.

    Relaciona os registros por ``user``, ``monster``. Herda BaseModel: use ``id`` (UUID) nas
    APIs; ``pk``/``seq_id`` são internos. Use os serviços de aplicação para operações de
    negócio, mantendo neste modelo as regras de persistência e os relacionamentos.
    """

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="economy_fights")
    monster = models.ForeignKey(Monster, on_delete=models.SET_NULL, null=True)
    won = models.BooleanField(default=False)
    rounds = models.PositiveIntegerField(default=0)
    fragments_earned = models.PositiveIntegerField(default=0)

    class Meta:
        verbose_name=_("Combate da economia")


class BattlePassSeason(BaseModel):
    """Temporada do passe de batalha, com período e preço de acesso premium. Herda BaseModel: use
    ``id`` (UUID) nas APIs; ``pk``/``seq_id`` são internos. Use os serviços de aplicação para
    operações de negócio, mantendo neste modelo as regras de persistência e os relacionamentos.
    """

    name = models.CharField(max_length=80)
    starts_at = models.DateTimeField()
    ends_at = models.DateTimeField()
    active = models.BooleanField(default=True)
    premium_price = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("50.00"))

    class Meta:
        verbose_name=_("Temporada do passe")


class BattlePassLevel(BaseModel):
    """Nível de uma temporada e requisito de experiência para desbloqueio.

    Relaciona os registros por ``season``. Herda BaseModel: use ``id`` (UUID) nas APIs;
    ``pk``/``seq_id`` são internos. Use os serviços de aplicação para operações de negócio,
    mantendo neste modelo as regras de persistência e os relacionamentos.
    """

    season = models.ForeignKey(BattlePassSeason, on_delete=models.CASCADE, related_name="levels")
    level = models.PositiveIntegerField()
    required_xp = models.PositiveIntegerField(default=0)

    class Meta:
        verbose_name=_("Nível do passe")
        unique_together = ("season", "level")
        ordering = ["level"]


class BattlePassReward(BaseModel):
    """Recompensa associada a um nível do passe, com condições de acesso e item entregue.

    Relaciona os registros por ``level_row``. Herda BaseModel: use ``id`` (UUID) nas APIs;
    ``pk``/``seq_id`` são internos. Use os serviços de aplicação para operações de negócio,
    mantendo neste modelo as regras de persistência e os relacionamentos.
    """

    level_row = models.ForeignKey(BattlePassLevel, on_delete=models.CASCADE, related_name="rewards")
    is_premium = models.BooleanField(default=False)
    item_id = models.PositiveIntegerField(default=57)
    item_name = models.CharField(max_length=120, default="Adena")
    enchant = models.PositiveIntegerField(default=0)
    quantity = models.PositiveIntegerField(default=1)
    description = models.CharField(max_length=200, blank=True)

    class Meta:
        verbose_name=_("Recompensa do passe")


class UserBattlePassProgress(BaseModel):
    """XP e acesso premium de um usuário em uma temporada do passe.

    Relaciona os registros por ``user``, ``season``. Herda BaseModel: use ``id`` (UUID) nas
    APIs; ``pk``/``seq_id`` são internos. Use os serviços de aplicação para operações de
    negócio, mantendo neste modelo as regras de persistência e os relacionamentos.
    """

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="battle_passes")
    season = models.ForeignKey(BattlePassSeason, on_delete=models.CASCADE, related_name="progress")
    xp = models.PositiveIntegerField(default=0)
    has_premium = models.BooleanField(default=False)
    auto_claim = models.BooleanField(default=False)

    class Meta:
        verbose_name=_("Progresso do passe")
        unique_together = ("user", "season")


class UserBattlePassClaim(BaseModel):
    """Registro de resgate de uma recompensa do passe pelo usuário.

    Relaciona os registros por ``user``, ``reward``. Herda BaseModel: use ``id`` (UUID) nas
    APIs; ``pk``/``seq_id`` são internos. Use os serviços de aplicação para operações de
    negócio, mantendo neste modelo as regras de persistência e os relacionamentos.
    """

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="battle_pass_claims")
    reward = models.ForeignKey(BattlePassReward, on_delete=models.CASCADE, related_name="claims")

    class Meta:
        verbose_name=_("Resgate do passe")
        unique_together = ("user", "reward")


class BattlePassQuest(BaseModel):
    """Missão configurada para gerar progresso no passe de batalha.

    Relaciona os registros por ``season``. Herda BaseModel: use ``id`` (UUID) nas APIs;
    ``pk``/``seq_id`` são internos. Use os serviços de aplicação para operações de negócio,
    mantendo neste modelo as regras de persistência e os relacionamentos.
    """

    season = models.ForeignKey(BattlePassSeason, on_delete=models.CASCADE, related_name="quests")
    name = models.CharField(max_length=120)
    description = models.CharField(max_length=300, blank=True)
    event = models.CharField(max_length=20, choices=[(s, s) for s in ("roulette", "dice", "slots", "fishing", "economy", "daily_bonus")])
    target = models.PositiveIntegerField(default=1)
    xp = models.PositiveIntegerField(default=25)
    period = models.CharField(
        max_length=10,
        choices=[
            ("daily", _("Diária")),
            ("weekly", _("Semanal")),
            ("season", _("Temporada")),
        ],
        default="daily",
    )
    active = models.BooleanField(default=True)

    class Meta:
        verbose_name = _("Missão do passe")
        verbose_name_plural = _("Missões do passe")


class BattlePassQuestClaim(BaseModel):
    """Registro de resgate de missão do passe por um usuário.

    Relaciona os registros por ``user``, ``quest``. Herda BaseModel: use ``id`` (UUID) nas APIs;
    ``pk``/``seq_id`` são internos. Use os serviços de aplicação para operações de negócio,
    mantendo neste modelo as regras de persistência e os relacionamentos.
    """

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    quest = models.ForeignKey(BattlePassQuest, on_delete=models.PROTECT)
    period_start = models.DateField()

    class Meta:
        verbose_name = _("Resgate de missão do passe")
        verbose_name_plural = _("Resgates de missão do passe")
        constraints = [models.UniqueConstraint(fields=["user", "quest", "period_start"], name="unique_quest_period_claim")]


class BattlePassExchange(BaseModel):
    """Troca configurada no conteúdo adicional do passe de batalha.

    Relaciona os registros por ``season``. Herda BaseModel: use ``id`` (UUID) nas APIs;
    ``pk``/``seq_id`` são internos. Use os serviços de aplicação para operações de negócio,
    mantendo neste modelo as regras de persistência e os relacionamentos.
    """

    season = models.ForeignKey(BattlePassSeason, on_delete=models.CASCADE, related_name="exchanges")
    name = models.CharField(max_length=120)
    required_item_id = models.PositiveIntegerField()
    required_enchant = models.PositiveIntegerField(default=0)
    required_quantity = models.PositiveIntegerField(default=1)
    rewards = models.JSONField(default=list)
    limit_per_user = models.PositiveIntegerField(default=1)
    active = models.BooleanField(default=True)

    class Meta:
        verbose_name = _("Troca do passe")
        verbose_name_plural = _("Trocas do passe")


class BattlePassMilestone(BaseModel):
    """Marco de progresso configurado para uma temporada do passe.

    Relaciona os registros por ``season``. Herda BaseModel: use ``id`` (UUID) nas APIs;
    ``pk``/``seq_id`` são internos. Use os serviços de aplicação para operações de negócio,
    mantendo neste modelo as regras de persistência e os relacionamentos.
    """

    season = models.ForeignKey(BattlePassSeason, on_delete=models.CASCADE, related_name="milestones")
    name = models.CharField(max_length=120)
    required_xp = models.PositiveIntegerField()
    rewards = models.JSONField(default=list)

    class Meta:
        verbose_name = _("Marco do passe")
        verbose_name_plural = _("Marcos do passe")


class GameRewardLog(BaseModel):
    """Histórico de recompensas dos jogos usado nas consultas e estatísticas.

    Relaciona os registros por ``user``, ``season``. Herda BaseModel: use ``id`` (UUID) nas
    APIs; ``pk``/``seq_id`` são internos. Use os serviços de aplicação para operações de
    negócio, mantendo neste modelo as regras de persistência e os relacionamentos.
    """

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    season = models.ForeignKey(BattlePassSeason, on_delete=models.SET_NULL, null=True, blank=True)
    kind = models.CharField(max_length=30)
    source = models.UUIDField(null=True, blank=True)
    label = models.CharField(max_length=200)
    rewards = models.JSONField(default=list)

    class Meta:
        verbose_name = _("Log de recompensa de jogo")
        verbose_name_plural = _("Logs de recompensa de jogo")


class DailyBonusSeason(BaseModel):
    """Temporada que organiza o calendário de recompensas diárias. Herda BaseModel: use ``id``
    (UUID) nas APIs; ``pk``/``seq_id`` são internos. Use os serviços de aplicação para operações
    de negócio, mantendo neste modelo as regras de persistência e os relacionamentos.
    """

    name = models.CharField(max_length=100)
    starts_on = models.DateField()
    ends_on = models.DateField()
    active = models.BooleanField(default=True)

    class Meta:
        verbose_name = _("Temporada de bônus diário")
        verbose_name_plural = _("Temporadas de bônus diário")


class DailyBonusDay(BaseModel):
    """Configuração de recompensa para um dia da temporada de bônus.

    Relaciona os registros por ``season``. Herda BaseModel: use ``id`` (UUID) nas APIs;
    ``pk``/``seq_id`` são internos. Use os serviços de aplicação para operações de negócio,
    mantendo neste modelo as regras de persistência e os relacionamentos.
    """

    season = models.ForeignKey(DailyBonusSeason, on_delete=models.CASCADE, related_name="days")
    day = models.PositiveIntegerField()
    rewards = models.JSONField(default=list)

    class Meta:
        verbose_name = _("Dia de bônus diário")
        verbose_name_plural = _("Dias de bônus diário")
        constraints = [models.UniqueConstraint(fields=["season", "day"], name="unique_daily_season_day")]
        ordering = ["day"]


class DailyBonusPoolEntry(BaseModel):
    """Entrada do conjunto de possíveis recompensas de bônus diário.

    Relaciona os registros por ``season``. Herda BaseModel: use ``id`` (UUID) nas APIs;
    ``pk``/``seq_id`` são internos. Use os serviços de aplicação para operações de negócio,
    mantendo neste modelo as regras de persistência e os relacionamentos.
    """

    season = models.ForeignKey(DailyBonusSeason, on_delete=models.CASCADE, related_name="pool")
    name = models.CharField(max_length=100)
    weight = models.PositiveIntegerField(default=1)
    rewards = models.JSONField(default=list)

    class Meta:
        verbose_name = _("Entrada do pool de bônus")
        verbose_name_plural = _("Entradas do pool de bônus")


class FishingBait(BaseModel):
    """Tipo de isca com parâmetros de compra e efeito sobre a pesca. Herda BaseModel: use ``id``
    (UUID) nas APIs; ``pk``/``seq_id`` são internos. Use os serviços de aplicação para operações
    de negócio, mantendo neste modelo as regras de persistência e os relacionamentos.
    """

    PAID_WITH_TOKENS = "tokens"
    PAID_WITH_BAITS = "baits"
    PAID_WITH_CHOICES = (
        (PAID_WITH_TOKENS, _("Fichas")),
        (PAID_WITH_BAITS, _("Iscas comuns")),
    )

    name = models.CharField(max_length=100)
    name_en = models.CharField(_("Nome (EN)"), max_length=100, blank=True)
    name_es = models.CharField(_("Nome (ES)"), max_length=100, blank=True)
    description = models.CharField(max_length=250, blank=True)
    description_en = models.CharField(_("Descrição (EN)"), max_length=250, blank=True)
    description_es = models.CharField(_("Descrição (ES)"), max_length=250, blank=True)
    paid_with = models.CharField(
        max_length=10,
        choices=PAID_WITH_CHOICES,
        default=PAID_WITH_TOKENS,
        help_text=_("Fichas compram isca comum; iscas comuns compram as encantadas."),
    )
    price = models.PositiveIntegerField(
        default=1,
        help_text=_("Custo em iscas comuns quando a isca é encantada."),
    )
    success_bonus = models.PositiveIntegerField(default=5)
    active = models.BooleanField(default=True)

    class Meta:
        verbose_name = _("Isca de pesca")
        verbose_name_plural = _("Iscas de pesca")


class UserFishingBait(BaseModel):
    """Estoque de uma isca pertencente ao usuário.

    Relaciona os registros por ``user``, ``bait``. Herda BaseModel: use ``id`` (UUID) nas APIs;
    ``pk``/``seq_id`` são internos. Use os serviços de aplicação para operações de negócio,
    mantendo neste modelo as regras de persistência e os relacionamentos.
    """

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    bait = models.ForeignKey(FishingBait, on_delete=models.PROTECT)
    quantity = models.PositiveIntegerField(default=0)

    class Meta:
        verbose_name = _("Isca do jogador")
        verbose_name_plural = _("Iscas do jogador")
        constraints = [models.UniqueConstraint(fields=["user", "bait"], name="unique_user_bait")]


class HuntQuest(BaseModel):
    """Missão da caça do dia, medida em estatísticas do personagem no jogo.

    ``metric`` lê PvP, PK, tempo online ou nível no gateway Lineage. ``rewards`` usa o mesmo
    contrato JSON dos prêmios do passe. Herda BaseModel: use ``id`` (UUID) nas APIs.
    """

    name = models.CharField(max_length=120)
    name_en = models.CharField(max_length=120, blank=True)
    name_es = models.CharField(max_length=120, blank=True)
    description = models.CharField(max_length=300, blank=True)
    description_en = models.CharField(max_length=300, blank=True)
    description_es = models.CharField(max_length=300, blank=True)
    metric = models.CharField(
        max_length=20,
        choices=[
            ("pvp", "PvP"),
            ("pk", "PK"),
            ("online_time", _("Tempo online")),
            ("level", _("Nível")),
        ],
        default="pvp",
    )
    target = models.PositiveIntegerField(default=1)
    period = models.CharField(
        max_length=10,
        choices=[("daily", _("Diária")), ("weekly", _("Semanal"))],
        default="daily",
    )
    rewards = models.JSONField(default=list)
    active = models.BooleanField(default=True)

    class Meta:
        verbose_name = _("Missão da caça")
        verbose_name_plural = _("Missões da caça")
        ordering = ["-created_at"]


class HuntSnapshot(BaseModel):
    """Marcação inicial das estatísticas do personagem no período da caça."""

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    login = models.CharField(max_length=45)
    character_id = models.PositiveIntegerField()
    period_start = models.DateField()
    pvp = models.PositiveIntegerField(default=0)
    pk_count = models.PositiveIntegerField(default=0)
    online_time = models.PositiveIntegerField(default=0)
    level = models.PositiveIntegerField(default=0)

    class Meta:
        verbose_name = _("Snapshot da caça")
        verbose_name_plural = _("Snapshots da caça")
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["user", "character_id", "period_start"],
                name="unique_hunt_snapshot_period",
            )
        ]


class HuntClaim(BaseModel):
    """Resgate de uma missão da caça no período corrente."""

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    quest = models.ForeignKey(HuntQuest, on_delete=models.PROTECT)
    character_id = models.PositiveIntegerField()
    period_start = models.DateField()

    class Meta:
        verbose_name = _("Resgate da caça")
        verbose_name_plural = _("Resgates da caça")
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["user", "quest", "period_start"],
                name="unique_hunt_claim_period",
            )
        ]
