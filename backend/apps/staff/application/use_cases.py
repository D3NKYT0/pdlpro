from __future__ import annotations

from decimal import Decimal, InvalidOperation

from django.conf import settings
from django.utils.text import slugify

from apps.content.domain.repositories import INewsAdminRepository
from apps.games.domain.repositories import IGameConfigAdminRepository
from apps.server.application.site_identity import (
    optional_https_url,
    optional_youtube_id,
)
from apps.server.application.use_cases import GetServerInfoUseCase
from apps.server.domain.character_creation import normalize_creation
from apps.server.domain.gateways import ILineageGateway, ItemModifiers
from apps.server.domain.item_catalog import IItemCatalog, IItemDisplayName
from apps.server.domain.item_delivery import (
    delivery_fields,
    validate_delivery_modifiers,
)
from apps.server.domain.repositories import (
    IIndexConfigRepository,
    IServicePriceRepository,
)
from apps.server.domain.unstuck import normalize_unstuck
from apps.shop.domain.repositories import IShopItemAdminRepository
from apps.wallet.domain.bonus import IPurchaseBonusPolicy
from apps.wallet.domain.coins import require_whole_coins
from apps.wallet.domain.repositories import ICoinAdminRepository
from common.architecture.base import UseCase
from common.architecture.exceptions import EntityNotFoundError, ValidationDomainError

DEFAULT_SERVICES = (
    ("CHANGE_NICKNAME", "Troca de nickname", Decimal("10.00")),
    ("CHANGE_SEX", "Troca de sexo", Decimal("10.00")),
    ("LINK_SLOT", "Slot extra de conta", Decimal("10.00")),
    ("UNSTUCK", "Destravar personagem", Decimal("0.00")),
    ("TELEPORT", "Teleporte para vila", Decimal("5.00")),
    ("APPEARANCE", "Visual (cabelo e rosto)", Decimal("5.00")),
    ("CLEAR_KARMA", "Limpar karma", Decimal("15.00")),
    ("CLEAR_PK", "Limpar PK", Decimal("20.00")),
)


def _panel_defaults(server_info: GetServerInfoUseCase, index_config: IIndexConfigRepository) -> dict:
    info = server_info.execute()
    row = index_config.get_active()
    return {
        "id": str(row.id) if row else None,
        "slogan": row.slogan if row else str(getattr(settings, "PROJECT_TITLE", "PDL PRO")),
        "name": info.name,
        "description": info.description,
        "chronicle": info.chronicle,
        "rates": info.rates,
        "enchant": info.enchant,
        "max_level": info.max_level,
        "character_creation": normalize_creation(getattr(row, "character_creation", {}) or {}, info.max_level),
        "unstuck_location": normalize_unstuck(getattr(row, "unstuck_location", None)),
        "features": info.features,
        "notes": info.notes,
        "coming_soon": bool(row.coming_soon) if row else False,
        "staff_only_login": bool(row.staff_only_login) if row else False,
        "allow_registration": bool(getattr(row, "allow_registration", True)) if row else True,
        "allow_l2_registration": bool(getattr(row, "allow_l2_registration", True)) if row else True,
        "coming_soon_show_info": bool(getattr(row, "coming_soon_show_info", False)) if row else False,
        "coming_soon_show_champions": bool(getattr(row, "coming_soon_show_champions", True)) if row else True,
        "coming_soon_title": (row.coming_soon_title if row else "") or "Em breve",
        "coming_soon_subtitle": (row.coming_soon_subtitle if row else "") or "",
        "coming_soon_at": info.coming_soon_at,
        "seo_title": str(getattr(row, "seo_title", "") or "") if row else "",
        "seo_description": str(getattr(row, "seo_description", "") or "") if row else "",
        "og_image": str(getattr(row, "og_image", "") or "") if row else "",
        "discord_url": str(getattr(row, "discord_url", "") or "") if row else "",
        "whatsapp_url": str(getattr(row, "whatsapp_url", "") or "") if row else "",
        "facebook_url": str(getattr(row, "facebook_url", "") or "") if row else "",
        "instagram_url": str(getattr(row, "instagram_url", "") or "") if row else "",
        "youtube_url": str(getattr(row, "youtube_url", "") or "") if row else "",
        "trailer_youtube_id": str(getattr(row, "trailer_youtube_id", "") or "") if row else "",
        "is_active": True,
    }


def _parse_coming_soon_at(raw) -> object | None:
    return _parse_optional_datetime(raw, field="coming_soon_at")


def _parse_optional_datetime(raw, *, field: str) -> object | None:
    from django.utils import timezone
    from django.utils.dateparse import parse_datetime

    if raw in (None, ""):
        return None
    text = str(raw).strip().replace("Z", "+00:00")
    parsed = parse_datetime(text)
    if parsed is None:
        raise ValidationDomainError(f"{field} precisa usar data e hora ISO 8601.")
    if timezone.is_naive(parsed):
        parsed = timezone.make_aware(parsed, timezone.get_current_timezone())
    return parsed


def _list_staff_service_prices(prices: IServicePriceRepository) -> list[dict]:
    existing = {row.code: row for row in prices.list_all()}
    payload = []
    for code, name, price in DEFAULT_SERVICES:
        row = existing.get(code)
        payload.append(
            {
                "code": code,
                "name": row.name if row else name,
                "price": str(row.price if row else price),
                "active": row.active if row else True,
            }
        )
    for code, row in existing.items():
        if code in {item[0] for item in DEFAULT_SERVICES}:
            continue
        payload.append({"code": row.code, "name": row.name, "price": str(row.price), "active": row.active})
    return payload


def _coin_config_payload(row, *, settings_module=settings) -> dict:
    if row is None:
        return {
            "id": None,
            "name": "Adena",
            "coin_id": 57,
            "multiplier": "1.00",
            "usd_multiplier": str(getattr(settings_module, "COINS_PER_USD", "5.00")),
            "game_units_per_coin": "1.00",
            "withdraw_fee_percent": "0.00",
            "active": True,
        }
    return {
        "id": str(row.id),
        "name": row.name,
        "coin_id": row.coin_id,
        "multiplier": str(row.multiplier),
        "usd_multiplier": str(row.usd_multiplier),
        "game_units_per_coin": str(row.game_units_per_coin),
        "withdraw_fee_percent": str(row.withdraw_fee_percent),
        "active": row.active,
    }


def _parse_game_rate(value) -> Decimal:
    """Valida a taxa do câmbio com o jogo: positiva, até duas casas e dentro da coluna."""
    try:
        rate = Decimal(str(value))
        valid = rate.is_finite() and 0 < rate < Decimal(10000000000) and rate == rate.quantize(Decimal("0.01"))
    except InvalidOperation:
        valid = False
    if not valid:
        raise ValidationDomainError("Informe unidades no jogo por moeda maior que zero, com até duas casas decimais.")
    return rate


def _wallet_promo_payload(row) -> dict:
    if row is None:
        return {
            "id": None,
            "percent": "10.00",
            "title": "Promoção de recarga",
            "description": "",
            "badge": "",
            "stacking_mode": "max",
            "first_purchase_active": False,
            "first_purchase_percent": "0.00",
            "pix_bonus_percent": "0.00",
            "active": False,
            "starts_at": None,
            "ends_at": None,
            "currently_active": False,
        }
    return {
        "id": str(row.id),
        "percent": str(row.percent),
        "title": row.title,
        "description": row.description,
        "badge": getattr(row, "badge", "") or "",
        "stacking_mode": getattr(row, "stacking_mode", "max") or "max",
        "first_purchase_active": bool(getattr(row, "first_purchase_active", False)),
        "first_purchase_percent": str(getattr(row, "first_purchase_percent", Decimal("0.00")) or "0.00"),
        "pix_bonus_percent": str(getattr(row, "pix_bonus_percent", Decimal("0.00")) or "0.00"),
        "active": row.active,
        "starts_at": row.starts_at.isoformat() if row.starts_at else None,
        "ends_at": row.ends_at.isoformat() if row.ends_at else None,
        "currently_active": row.is_currently_active(),
    }


def _bonus_tier_payload(row) -> dict:
    return {
        "id": str(row.id),
        "min_amount": str(row.min_amount),
        "max_amount": str(row.max_amount) if row.max_amount is not None else None,
        "percent": str(row.percent),
        "description": row.description,
        "active": row.active,
        "order": row.order,
    }


def _coin_package_payload(row) -> dict:
    prices = {p.currency_code: str(p.amount) for p in row.prices.all()}
    if not prices:
        if row.price_brl:
            prices["BRL"] = str(row.price_brl)
        if row.price_usd:
            prices["USD"] = str(row.price_usd)
    return {
        "id": str(row.id),
        "code": row.code,
        "name": row.name,
        "coins": str(row.coins),
        "price_brl": str(row.price_brl),
        "price_usd": str(row.price_usd),
        "prices": prices,
        "badge": row.badge or "",
        "active": bool(row.active),
        "sort_order": int(row.sort_order or 0),
    }


class GetPanelSettingsUseCase(UseCase[None, dict]):
    """Retorna as configurações efetivas do painel, usando padrões quando não há configuração
    persistida.

    Uso: resolva pelo container e chame ``execute(data)`` com ``None`` (ou omita o argumento). O
    retorno é ``dict``.
    """

    def __init__(self, server_info: GetServerInfoUseCase, index_config: IIndexConfigRepository) -> None:
        self._server_info = server_info
        self._index_config = index_config

    def execute(self, data: None = None) -> dict:
        return _panel_defaults(self._server_info, self._index_config)


class UpdatePanelSettingsUseCase(UseCase[dict, dict]):
    """Cria ou atualiza a configuração ativa do painel e retorna os valores efetivos.

    Uso: resolva pelo container e chame ``execute(data)`` com ``dict``. O retorno é ``dict``.
    """

    def __init__(self, server_info: GetServerInfoUseCase, index_config: IIndexConfigRepository) -> None:
        self._server_info = server_info
        self._index_config = index_config

    def execute(self, data: dict) -> dict:
        row = self._index_config.get_active()
        if row is None:
            row = self._index_config.new()
        row.slogan = str(data.get("slogan") or row.slogan or "")
        # PUT parcial: chave ausente preserva o valor gravado.
        for field in ("name", "description", "chronicle"):
            if field in data:
                setattr(row, field, str(data.get(field) or ""))
            elif not getattr(row, field, None):
                setattr(row, field, "")
        row.rates = data.get("rates") or row.rates or {}
        row.enchant = data.get("enchant") or row.enchant or {}
        row.max_level = int(data.get("max_level") or row.max_level or 80)
        row.character_creation = normalize_creation(
            data.get("character_creation", getattr(row, "character_creation", {}) or {}), row.max_level
        )
        row.unstuck_location = normalize_unstuck(data.get("unstuck_location", getattr(row, "unstuck_location", None)))
        features = data.get("features")
        if isinstance(features, str):
            features = [line.strip() for line in features.splitlines() if line.strip()]
        row.features = features if features is not None else row.features
        row.notes = data.get("notes") or row.notes or {}
        if "coming_soon" in data:
            row.coming_soon = bool(data.get("coming_soon"))
        if "staff_only_login" in data:
            row.staff_only_login = bool(data.get("staff_only_login"))
        if "allow_registration" in data:
            row.allow_registration = bool(data.get("allow_registration"))
        if "allow_l2_registration" in data:
            row.allow_l2_registration = bool(data.get("allow_l2_registration"))
        if "coming_soon_show_info" in data:
            row.coming_soon_show_info = bool(data.get("coming_soon_show_info"))
        if "coming_soon_show_champions" in data:
            row.coming_soon_show_champions = bool(data.get("coming_soon_show_champions"))
        if "coming_soon_title" in data:
            row.coming_soon_title = str(data.get("coming_soon_title") or "").strip()[:200]
        if "coming_soon_subtitle" in data:
            row.coming_soon_subtitle = str(data.get("coming_soon_subtitle") or "").strip()[:300]
        if "coming_soon_at" in data:
            row.coming_soon_at = _parse_coming_soon_at(data.get("coming_soon_at"))
        if "seo_title" in data:
            row.seo_title = str(data.get("seo_title") or "").strip()[:200]
        if "seo_description" in data:
            row.seo_description = str(data.get("seo_description") or "").strip()[:500]
        if "og_image" in data:
            row.og_image = str(data.get("og_image") or "").strip()[:300]
        if "discord_url" in data:
            row.discord_url = optional_https_url(data.get("discord_url"), "discord_url")
        if "whatsapp_url" in data:
            row.whatsapp_url = optional_https_url(data.get("whatsapp_url"), "whatsapp_url")
        if "facebook_url" in data:
            row.facebook_url = optional_https_url(data.get("facebook_url"), "facebook_url")
        if "instagram_url" in data:
            row.instagram_url = optional_https_url(data.get("instagram_url"), "instagram_url")
        if "youtube_url" in data:
            row.youtube_url = optional_https_url(data.get("youtube_url"), "youtube_url")
        if "trailer_youtube_id" in data:
            row.trailer_youtube_id = optional_youtube_id(data.get("trailer_youtube_id"), "trailer_youtube_id")
        if row.coming_soon and row.coming_soon_at is None:
            raise ValidationDomainError("Defina a data e hora do lançamento para ativar o Coming Soon.")
        if not row.coming_soon_title:
            row.coming_soon_title = "Em breve"
        row.is_active = True
        self._index_config.save(row)
        return _panel_defaults(self._server_info, self._index_config)


class ListStaffServicePricesUseCase(UseCase[None, list[dict]]):
    """Lista os preços administrativos dos serviços, incluindo os códigos previstos pelo painel.

    Uso: resolva pelo container e chame ``execute(data)`` com ``None`` (ou omita o argumento). O
    retorno é ``list[dict]``.
    """

    def __init__(self, prices: IServicePriceRepository) -> None:
        self._prices = prices

    def execute(self, data: None = None) -> list[dict]:
        return _list_staff_service_prices(self._prices)


class UpsertStaffServicePricesUseCase(UseCase[list[dict], list[dict]]):
    """Cria ou atualiza preços por código de serviço e retorna a lista resultante.

    Uso: resolva pelo container e chame ``execute(data)`` com ``list[dict]``. O retorno é
    ``list[dict]``.
    """

    def __init__(self, prices: IServicePriceRepository) -> None:
        self._prices = prices

    def execute(self, data: list[dict]) -> list[dict]:
        if not data:
            raise ValidationDomainError("Informe ao menos um serviço.")
        for item in data:
            code = str(item.get("code") or "").strip().upper()
            if not code:
                raise ValidationDomainError("Código do serviço é obrigatório.")
            price = require_whole_coins(Decimal(str(item.get("price") or "0")))
            if price < 0:
                raise ValidationDomainError("O preço não pode ser negativo.")
            self._prices.upsert(
                code=code,
                name=str(item.get("name") or code),
                price=price,
                active=bool(item.get("active", True)),
            )
        return _list_staff_service_prices(self._prices)


class GetStaffCoinConfigUseCase(UseCase[None, dict]):
    """Obtém a configuração ativa de moedas, a mais recente ou os valores padrão quando não há
    registro.

    Uso: resolva pelo container e chame ``execute(data)`` com ``None`` (ou omita o argumento). O
    retorno é ``dict``.
    """

    def __init__(self, coins: ICoinAdminRepository) -> None:
        self._coins = coins

    def execute(self, data: None = None) -> dict:
        return _coin_config_payload(self._coins.get_coin_config())


class UpdateStaffCoinConfigUseCase(UseCase[dict, dict]):
    """Salva identificação da moeda, multiplicadores e taxa de retirada e retorna a configuração
    atualizada.

    Uso: resolva pelo container e chame ``execute(data)`` com ``dict``. O retorno é ``dict``.
    """

    def __init__(self, coins: ICoinAdminRepository, item_names: IItemDisplayName) -> None:
        self._coins = coins
        self._item_names = item_names

    def execute(self, data: dict) -> dict:
        row = self._coins.get_coin_config()
        if row is None:
            row = self._coins.new_coin_config(name="Adena")
        row.coin_id = int(data.get("coin_id") or row.coin_id or 57)
        row.name = self._item_names.display_name(row.coin_id)
        row.multiplier = Decimal(str(data.get("multiplier") or row.multiplier or "1"))
        row.usd_multiplier = Decimal(str(data.get("usd_multiplier") or row.usd_multiplier or "5"))
        if "game_units_per_coin" in data:
            row.game_units_per_coin = _parse_game_rate(data["game_units_per_coin"])
        row.withdraw_fee_percent = Decimal(str(data.get("withdraw_fee_percent") or row.withdraw_fee_percent or "0"))
        row.active = True
        self._coins.save_coin_config(row)
        return _coin_config_payload(self._coins.get_coin_config())


class GetStaffWalletPromoUseCase(UseCase[None, dict]):
    """Obtém a promoção de recarga ativa, a mais recente ou valores padrão sem campanha.

    Uso: resolva pelo container e chame ``execute(data)`` com ``None`` (ou omita o argumento). O
    retorno é ``dict``.
    """

    def __init__(self, coins: ICoinAdminRepository) -> None:
        self._coins = coins

    def execute(self, data: None = None) -> dict:
        return _wallet_promo_payload(self._coins.get_promo())


class UpdateStaffWalletPromoUseCase(UseCase[dict, dict]):
    """Cria ou atualiza a campanha de banner/bônus de recarga da carteira.

    Uso: resolva pelo container e chame ``execute(data)`` com ``dict``. O retorno é ``dict``.
    """

    def __init__(self, coins: ICoinAdminRepository) -> None:
        self._coins = coins

    def execute(self, data: dict) -> dict:
        row = self._coins.get_promo()
        if row is None:
            row = self._coins.new_promo(title="Promoção de recarga", percent=Decimal("10.00"), active=False)
        title = str(data.get("title") or "").strip()
        if not title:
            raise ValidationDomainError("Informe o título da promoção.")
        percent = Decimal(str(data.get("percent") if data.get("percent") is not None else row.percent or "0"))
        if percent < 0 or percent > 100:
            raise ValidationDomainError("O percentual da promoção deve estar entre 0 e 100.")
        row.title = title
        row.description = str(data.get("description") or "")
        row.badge = str(data.get("badge") or "").strip()
        stacking = str(data.get("stacking_mode") or "max").strip().lower()
        row.stacking_mode = stacking if stacking in {"max", "sum"} else "max"
        row.first_purchase_active = bool(data.get("first_purchase_active", False))
        fp_percent = Decimal(str(data.get("first_purchase_percent") if data.get("first_purchase_percent") is not None else 0))
        if fp_percent < 0 or fp_percent > 500:
            raise ValidationDomainError("O percentual de 1ª recarga deve estar entre 0 e 500.")
        row.first_purchase_percent = fp_percent
        pix_percent = Decimal(str(data.get("pix_bonus_percent") if data.get("pix_bonus_percent") is not None else 0))
        if pix_percent < 0 or pix_percent > 100:
            raise ValidationDomainError("O percentual de bônus PIX deve estar entre 0 e 100.")
        row.pix_bonus_percent = pix_percent

        row.percent = percent
        row.active = bool(data.get("active", row.active))
        row.starts_at = _parse_optional_datetime(data.get("starts_at"), field="starts_at")
        row.ends_at = _parse_optional_datetime(data.get("ends_at"), field="ends_at")
        if row.starts_at and row.ends_at and row.ends_at <= row.starts_at:
            raise ValidationDomainError("A data final deve ser posterior ao início da promoção.")
        self._coins.save_promo(row)
        return _wallet_promo_payload(row)


class ListStaffBonusTiersUseCase(UseCase[None, list[dict]]):
    """Lista todas as faixas progressivas de bônus por quantidade de moedas."""

    def __init__(self, coins: ICoinAdminRepository) -> None:
        self._coins = coins

    def execute(self, data: None = None) -> list[dict]:
        return [_bonus_tier_payload(row) for row in self._coins.list_bonus_tiers()]


class UpsertStaffBonusTierUseCase(UseCase[dict, dict]):
    """Cria ou atualiza uma faixa progressiva de bônus de recarga."""

    def __init__(self, coins: ICoinAdminRepository) -> None:
        self._coins = coins

    def execute(self, data: dict) -> dict:
        tier_id = str(data.get("id") or "").strip()
        row = self._coins.get_bonus_tier(tier_id) if tier_id else None
        if row is None:
            row = self._coins.new_bonus_tier()

        try:
            min_amount = Decimal(str(data.get("min_amount") if data.get("min_amount") is not None else 0))
        except (InvalidOperation, ValueError, TypeError):
            raise ValidationDomainError("Quantidade mínima inválida.") from None
        if min_amount < 0:
            raise ValidationDomainError("A quantidade mínima de moedas não pode ser negativa.")

        max_amount = None
        if data.get("max_amount") not in (None, ""):
            try:
                max_amount = Decimal(str(data["max_amount"]))
            except (InvalidOperation, ValueError, TypeError):
                raise ValidationDomainError("Quantidade máxima inválida.") from None
            if max_amount < min_amount:
                raise ValidationDomainError("A quantidade máxima deve ser maior ou igual à mínima.")

        try:
            percent = Decimal(str(data.get("percent") if data.get("percent") is not None else 0))
        except (InvalidOperation, ValueError, TypeError):
            raise ValidationDomainError("Percentual inválido.") from None
        if percent < 0 or percent > 100:
            raise ValidationDomainError("O percentual de bônus deve estar entre 0 e 100.")

        description = str(data.get("description") or "").strip() or f"Bônus de {percent}%"
        order = int(data.get("order") or 0)
        active = bool(data.get("active", True))

        row.min_amount = min_amount
        row.max_amount = max_amount
        row.percent = percent
        row.description = description
        row.order = order
        row.active = active

        self._coins.save_bonus_tier(row)
        return _bonus_tier_payload(row)


class DeleteStaffBonusTierUseCase(UseCase[str, dict]):
    """Exclui uma faixa de bônus pelo ID."""

    def __init__(self, coins: ICoinAdminRepository) -> None:
        self._coins = coins

    def execute(self, data: str) -> dict:
        tier = self._coins.get_bonus_tier(data)
        if tier is not None:
            self._coins.delete_bonus_tier(tier)
            return {"deleted": True, "id": str(data)}
        return {"deleted": False, "id": str(data)}


class PreviewStaffBonusSimulationUseCase(UseCase[dict, dict]):
    """Simula o cálculo de bônus em tempo real para o painel staff."""

    def __init__(self, bonus_policy: IPurchaseBonusPolicy) -> None:
        self._bonus_policy = bonus_policy

    def execute(self, data: dict) -> dict:
        try:
            amount = Decimal(str(data.get("amount") or 0))
        except (InvalidOperation, ValueError, TypeError):
            amount = Decimal("0.00")
        payment_method = str(data.get("payment_method") or "")
        is_first_purchase = bool(data.get("is_first_purchase", False))
        result = self._bonus_policy.preview(
            amount,
            payment_method=payment_method,
            is_first_purchase=is_first_purchase,
        )
        return {
            "amount": str(result.amount),
            "bonus": str(result.bonus),
            "percent": str(result.percent),
            "total": str(result.total),
            "description": result.description,
            "tier_bonus": str(result.tier_bonus),
            "promo_bonus": str(result.promo_bonus),
            "pix_bonus": str(result.pix_bonus),
            "first_purchase_bonus": str(result.first_purchase_bonus),
            "total_percent": str(result.percent),
            "bonus_coins": str(result.bonus),
            "total_coins": str(result.total),
            "rule_applied": result.description,
            "breakdown": {
                "tier_bonus": str(result.tier_bonus),
                "promo_bonus": str(result.promo_bonus),
                "pix_bonus": str(result.pix_bonus),
                "first_purchase_bonus": str(result.first_purchase_bonus),
            },
        }


class ListStaffCoinPackagesUseCase(UseCase[None, list[dict]]):
    """Lista todos os pacotes de recarga da carteira para administração.

    Uso: resolva pelo container e chame ``execute(data)`` com ``None`` (ou omita o argumento). O
    retorno é ``list[dict]``.
    """

    def __init__(self, coins: ICoinAdminRepository) -> None:
        self._coins = coins

    def execute(self, data: None = None) -> list[dict]:
        return [_coin_package_payload(row) for row in self._coins.list_coin_packages()]


class UpsertStaffCoinPackageUseCase(UseCase[dict, dict]):
    """Cria ou atualiza um pacote de recarga com preços em BRL e USD.

    Uso: resolva pelo container e chame ``execute(data)`` com ``dict``. O retorno é ``dict``.
    """

    def __init__(self, coins: ICoinAdminRepository) -> None:
        self._coins = coins

    def execute(self, data: dict) -> dict:
        package_id = str(data.get("id") or "").strip()
        row = self._coins.get_coin_package(package_id) if package_id else None
        if package_id and row is None:
            raise EntityNotFoundError("Pacote de moedas não encontrado.")
        if row is None:
            row = self._coins.new_coin_package()

        code = str(data.get("code") or row.code or "").strip().lower()
        code = slugify(code) or code
        if not code:
            raise ValidationDomainError("Informe o código do pacote.")
        if len(code) > 40:
            raise ValidationDomainError("O código do pacote pode ter no máximo 40 caracteres.")
        duplicate = self._coins.find_coin_package_by_code(code)
        if duplicate is not None and (row.id is None or duplicate.id != row.id):
            raise ValidationDomainError("Já existe um pacote com este código.")

        name = str(data.get("name") or "").strip()
        if not name:
            raise ValidationDomainError("Informe o nome do pacote.")
        if len(name) > 80:
            raise ValidationDomainError("O nome do pacote pode ter no máximo 80 caracteres.")

        coins = require_whole_coins(Decimal(str(data.get("coins") if data.get("coins") is not None else row.coins or "0")))
        price_brl = Decimal(str(data.get("price_brl") if data.get("price_brl") is not None else row.price_brl or "0"))
        price_usd = Decimal(str(data.get("price_usd") if data.get("price_usd") is not None else row.price_usd or "0"))
        if coins <= 0:
            raise ValidationDomainError("A quantidade de moedas deve ser maior que zero.")
        if price_brl < 0 or price_usd < 0:
            raise ValidationDomainError("Os preços não podem ser negativos.")

        badge = str(data.get("badge") if data.get("badge") is not None else row.badge or "").strip()
        if len(badge) > 40:
            raise ValidationDomainError("O selo do pacote pode ter no máximo 40 caracteres.")
        sort_order = int(data.get("sort_order") if data.get("sort_order") is not None else row.sort_order or 0)
        if sort_order < 0:
            raise ValidationDomainError("A ordem de exibição não pode ser negativa.")

        prices_input = data.get("prices")
        prices_to_save: dict[str, Decimal] = {}
        if isinstance(prices_input, dict):
            for curr, amt in prices_input.items():
                curr = str(curr).strip().upper()
                if curr and amt is not None and str(amt).strip():
                    try:
                        amt_dec = Decimal(str(amt))
                        if amt_dec >= 0:
                            prices_to_save[curr] = amt_dec
                            if curr == "BRL":
                                price_brl = amt_dec
                            elif curr == "USD":
                                price_usd = amt_dec
                    except (ArithmeticError, ValueError):
                        continue
        else:
            if price_brl > 0:
                prices_to_save["BRL"] = price_brl
            if price_usd > 0:
                prices_to_save["USD"] = price_usd

        row.code = code
        row.name = name
        row.coins = coins
        row.price_brl = price_brl
        row.price_usd = price_usd
        row.badge = badge
        row.active = bool(data.get("active", True if row.id is None else row.active))
        row.sort_order = sort_order
        self._coins.save_coin_package(row, prices=prices_to_save)
        return _coin_package_payload(row)


class DeleteStaffCoinPackageUseCase(UseCase[dict, dict]):
    """Remove um pacote de recarga da carteira.

    Uso: resolva pelo container e chame ``execute(data)`` com ``dict`` contendo ``id``. O retorno
    é ``dict`` com ``deleted``.
    """

    def __init__(self, coins: ICoinAdminRepository) -> None:
        self._coins = coins

    def execute(self, data: dict) -> dict:
        package_id = str(data.get("id") or "").strip()
        if not package_id:
            raise ValidationDomainError("Informe o pacote a remover.")
        row = self._coins.get_coin_package(package_id)
        if row is None:
            raise EntityNotFoundError("Pacote de moedas não encontrado.")
        self._coins.delete_coin_package(row)
        return {"deleted": True}


def _charge_currency_payload(row) -> dict:
    return {
        "code": row.code,
        "enabled": bool(row.enabled),
        "coins_per_unit": str(row.coins_per_unit),
        "sort_order": int(row.sort_order or 0),
        "settlement": bool(row.settlement),
    }


class ListStaffChargeCurrenciesUseCase(UseCase[None, list[dict]]):
    """Lista todas as moedas de cobrança para administração.

    Uso: resolva pelo container e chame ``execute()``. O retorno é ``list[dict]``.
    """

    def __init__(self, coins: ICoinAdminRepository) -> None:
        self._coins = coins

    def execute(self, data: None = None) -> list[dict]:
        return [_charge_currency_payload(row) for row in self._coins.list_charge_currencies()]


class UpsertStaffChargeCurrencyUseCase(UseCase[dict, dict]):
    """Cria ou atualiza uma moeda de cobrança."""

    def __init__(self, coins: ICoinAdminRepository) -> None:
        self._coins = coins

    def execute(self, data: dict) -> dict:
        import re

        code = str(data.get("code") or "").strip().upper()
        if not re.match(r"^[A-Z]{3}$", code):
            raise ValidationDomainError("Código de moeda inválido. Use 3 letras maiúsculas (ISO 4217).")

        row = self._coins.get_charge_currency(code)
        if row is None:
            row = self._coins.new_charge_currency(code=code)

        coins_per_unit = Decimal(str(data.get("coins_per_unit") if data.get("coins_per_unit") is not None else getattr(row, "coins_per_unit", "1.00") or "1.00"))
        if coins_per_unit <= 0:
            raise ValidationDomainError("A taxa da moeda deve ser maior que zero.")

        enabled = bool(data.get("enabled", True if getattr(row, "pk", None) is None else row.enabled))
        settlement = bool(data.get("settlement", False if getattr(row, "pk", None) is None else row.settlement))

        if row.settlement and not enabled:
            raise ValidationDomainError("A moeda de liquidação não pode ser desabilitada.")

        if settlement and not enabled:
            raise ValidationDomainError("A moeda de liquidação deve estar habilitada.")

        row.code = code
        row.coins_per_unit = coins_per_unit
        row.enabled = enabled
        row.sort_order = int(data.get("sort_order") if data.get("sort_order") is not None else getattr(row, "sort_order", 0) or 0)
        row.settlement = settlement

        self._coins.save_charge_currency(row)
        return _charge_currency_payload(row)


class DeleteStaffChargeCurrencyUseCase(UseCase[dict, dict]):
    """Remove uma moeda de cobrança."""

    def __init__(self, coins: ICoinAdminRepository) -> None:
        self._coins = coins

    def execute(self, data: dict) -> dict:
        code = str(data.get("code") or "").strip().upper()
        if not code:
            raise ValidationDomainError("Informe a moeda a remover.")
        row = self._coins.get_charge_currency(code)
        if row is None:
            raise EntityNotFoundError("Moeda de cobrança não encontrada.")
        if row.settlement:
            raise ValidationDomainError("A moeda de liquidação não pode ser removida.")
        self._coins.delete_charge_currency(row)
        return {"deleted": True, "code": code}


class ListStaffShopItemsUseCase(UseCase[None, list[dict]]):
    """Lista todos os produtos da loja para administração, inclusive os inativos.

    Uso: resolva pelo container e chame ``execute(data)`` com ``None`` (ou omita o argumento). O
    retorno é ``list[dict]``.
    """

    def __init__(self, shop_items: IShopItemAdminRepository) -> None:
        self._shop_items = shop_items

    def execute(self, data: None = None) -> list[dict]:
        return [
            {
                "id": str(item.id),
                "name": item.name,
                "item_id": item.item_id,
                "price": str(item.price),
                "quantity": item.quantity,
                "active": item.active,
                **delivery_fields(item.enchant, item.modifiers),
                **({"image_url": item.image.url} if item.image else {}),
            }
            for item in self._shop_items.list_all()
        ]


class UpsertStaffShopItemUseCase(UseCase[dict, dict]):
    """Cria ou atualiza um produto da loja com identificação do item, preço, quantidade e ativação.

    Uso: resolva pelo container e chame ``execute(data)`` com ``dict``. O retorno é ``dict``.
    """

    def __init__(self, shop_items: IShopItemAdminRepository, catalog: IItemCatalog, lineage: ILineageGateway) -> None:
        self._shop_items = shop_items
        self._catalog = catalog
        self._lineage = lineage

    def execute(self, data: dict) -> dict:
        item_id = int(data.get("item_id") or 0)
        if item_id <= 0:
            raise ValidationDomainError("Informe o ID do item no jogo.")
        # Nome de catálogo definido pelo staff; vazio usa o nome do item no jogo.
        name = str(data.get("name") or "").strip()[:100] or self._catalog.display_name(item_id)
        price = require_whole_coins(Decimal(str(data.get("price") or "0")))
        quantity = int(data.get("quantity") or 1)
        active = bool(data.get("active", True))
        row = self._shop_items.get_by_id(data["id"]) if data.get("id") else None
        enchant = data.get("enchant", row.enchant if row else 0)
        modifiers = ItemModifiers.from_mapping(data.get("modifiers", row.modifiers if row else {}))
        if not modifiers.is_empty:
            validate_delivery_modifiers(modifiers, self._lineage.delivery_modifier_fields(), self._catalog.metadata(item_id)["category"])
        if row is None:
            row = self._shop_items.new(name=name, item_id=item_id, price=price, quantity=quantity, active=active)
        else:
            row.name = name
            row.item_id = item_id
            row.price = price
            row.quantity = quantity
            row.active = active
        row.enchant = enchant
        row.modifiers = modifiers.nonzero()
        if "image" in data:
            row.image = data["image"]
        self._shop_items.save(row)
        return {
            "id": str(row.id),
            "name": row.name,
            "item_id": row.item_id,
            "price": str(row.price),
            "quantity": row.quantity,
            "active": row.active,
            **delivery_fields(row.enchant, row.modifiers),
            **({"image_url": row.image.url} if row.image else {}),
        }


def _dump_staff_news(row) -> dict:
    return {
        "id": str(row.id),
        "slug": row.slug,
        "title": row.title,
        "title_en": row.title_en,
        "title_es": row.title_es,
        "excerpt": row.excerpt,
        "excerpt_en": row.excerpt_en,
        "excerpt_es": row.excerpt_es,
        "body": row.body,
        "body_en": row.body_en,
        "body_es": row.body_es,
        "is_published": row.is_published,
        "published_at": row.published_at.isoformat() if row.published_at else None,
    }


class ListStaffNewsUseCase(UseCase[None, list[dict]]):
    """Lista notícias para administração, incluindo rascunhos e estado de publicação.

    Uso: resolva pelo container e chame ``execute(data)`` com ``None`` (ou omita o argumento). O
    retorno é ``list[dict]``.
    """

    def __init__(self, news: INewsAdminRepository) -> None:
        self._news = news

    def execute(self, data: None = None) -> list[dict]:
        return [_dump_staff_news(item) for item in self._news.list_all()]


class UpsertStaffNewsUseCase(UseCase[dict, dict]):
    """Cria ou atualiza notícia, verifica os dados necessários e trata o slug antes de persistir.

    Uso: resolva pelo container e chame ``execute(data)`` com ``dict``. O retorno é ``dict``.
    """

    def __init__(self, news: INewsAdminRepository) -> None:
        self._news = news

    def execute(self, data: dict) -> dict:
        from common.richtext import is_rich_text_empty, sanitize_rich_text

        title = str(data.get("title") or "").strip()
        body = sanitize_rich_text(str(data.get("body") or ""))
        if not title or is_rich_text_empty(body):
            raise ValidationDomainError("Título e conteúdo são obrigatórios.")
        row = self._news.get_by_id(data["id"]) if data.get("id") else None
        if row is None:
            row = self._news.new(title=title, body=body)
            base = slugify(title)[:180] or "noticia"
            slug = base
            suffix = 2
            while self._news.slug_exists(slug):
                slug = f"{base}-{suffix}"
                suffix += 1
            row.slug = slug
        row.title = title
        row.title_en = str(data.get("title_en") or "").strip()[:200]
        row.title_es = str(data.get("title_es") or "").strip()[:200]
        row.body = body
        row.body_en = sanitize_rich_text(str(data.get("body_en") or ""))
        row.body_es = sanitize_rich_text(str(data.get("body_es") or ""))
        row.excerpt = str(data.get("excerpt") or "")[:300]
        row.excerpt_en = str(data.get("excerpt_en") or "").strip()[:300]
        row.excerpt_es = str(data.get("excerpt_es") or "").strip()[:300]
        if data.get("slug"):
            row.slug = slugify(str(data["slug"]))[:200]
        row.is_published = bool(data.get("is_published", False))
        self._news.save(row)
        return _dump_staff_news(row)


class ListStaffGamesUseCase(UseCase[None, list[dict]]):
    """Lista todos os jogos e suas configurações para administração.

    Uso: resolva pelo container e chame ``execute(data)`` com ``None`` (ou omita o argumento). O
    retorno é ``list[dict]``.
    """

    def __init__(self, games: IGameConfigAdminRepository) -> None:
        self._games = games

    def execute(self, data: None = None) -> list[dict]:
        return [
            {
                "id": str(item.id),
                "code": item.code,
                "name": item.name,
                "active": item.active,
                "settings": item.settings or {},
            }
            for item in self._games.list_all()
        ]


class ToggleStaffGameUseCase(UseCase[dict, dict]):
    """Altera ativação e configurações de um jogo identificado por UUID ou código.

    Uso: resolva pelo container e chame ``execute(data)`` com ``dict``. O retorno é ``dict``.
    """

    def __init__(self, games: IGameConfigAdminRepository) -> None:
        self._games = games

    def execute(self, data: dict) -> dict:
        row = self._games.get_by_id(data["id"]) if data.get("id") else None
        if row is None:
            row = self._games.get_by_code(str(data.get("code") or ""))
        if row is None:
            raise EntityNotFoundError("Jogo não encontrado.")
        if "active" in data:
            row.active = bool(data.get("active"))
        if isinstance(data.get("settings"), dict):
            row.settings = data["settings"]
        if data.get("name"):
            row.name = str(data["name"])
        self._games.save(row)
        return {"id": str(row.id), "code": row.code, "name": row.name, "active": row.active, "settings": row.settings}


class DeleteStaffNewsUseCase(UseCase[dict, dict]):
    """Exclui o cadastro por UUID, preservando dependências e históricos."""

    def __init__(self, news: INewsAdminRepository) -> None:
        self._repository = news

    def execute(self, data: dict) -> dict:
        from apps.staff.application.parsing import parse_required_uuid

        return {"deleted": self._repository.delete(parse_required_uuid(data.get("id") if isinstance(data, dict) else None))}


class DeleteStaffShopItemUseCase(UseCase[dict, dict]):
    """Exclui o cadastro por UUID, preservando dependências e históricos."""

    def __init__(self, shop_items: IShopItemAdminRepository) -> None:
        self._repository = shop_items

    def execute(self, data: dict) -> dict:
        from apps.staff.application.parsing import parse_required_uuid

        return {"deleted": self._repository.delete(parse_required_uuid(data.get("id") if isinstance(data, dict) else None))}


class DeleteStaffGameUseCase(UseCase[dict, dict]):
    """Exclui o cadastro por UUID, preservando dependências e históricos."""

    def __init__(self, games: IGameConfigAdminRepository) -> None:
        self._repository = games

    def execute(self, data: dict) -> dict:
        from apps.staff.application.parsing import parse_required_uuid

        return {"deleted": self._repository.delete(parse_required_uuid(data.get("id") if isinstance(data, dict) else None))}
