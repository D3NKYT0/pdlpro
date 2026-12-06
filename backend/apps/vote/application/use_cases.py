"""Casos de uso do vote reward: painel do jogador, resgate e configuração da equipe."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from uuid import UUID

from apps.games.application.rewards import grant_rewards
from apps.games.domain.repositories import IBagRepository
from apps.server.domain.access import IAccountAccessService
from apps.server.domain.gateways import ILineageGateway
from apps.vote.application.rewards import validate_vote_rewards
from apps.vote.domain import policy
from apps.vote.domain.entities import TopsiteConfig, VoteClaimRecord, VoteSettingsData
from apps.vote.domain.exceptions import (
    InvalidVoteConfigError,
    TopsiteNotFoundError,
    VoteCheckUnavailableError,
    VoteCooldownError,
    VoteDisabledError,
    VoteIpInUseError,
    VoteNotConfirmedError,
)
from apps.vote.domain.repositories import IVoteCheckGateway, IVoteRepository
from apps.vote.domain.topsites import (
    PROVIDERS,
    TopsiteProvider,
    VoteCheckResult,
    get_provider,
    missing_fields,
    provider_catalog,
    render_url,
)
from apps.wallet.domain.repositories import IWalletRepository
from common.architecture.base import UnitOfWork, UseCase
from common.architecture.exceptions import AuthorizationError, EntityNotFoundError
from common.crypto import IFieldCipher

logger = logging.getLogger(__name__)

KIND_VOTE = "vote"
KIND_COMBO = "combo"
SNIPPET_LIMIT = 400


def now_utc() -> datetime:
    """Relógio do módulo; os testes substituem esta função para controlar o tempo."""

    return datetime.now(UTC)


@dataclass(frozen=True, slots=True)
class VoteActor:
    """Jogador autenticado e IP confiável da requisição (``extract_client_ip``)."""

    user_id: UUID
    username: str
    ip: str | None = None


@dataclass(frozen=True, slots=True)
class ClaimVoteInput:
    """Resgate de um topsite. ``login``/``char_id`` são exigidos na entrega ao personagem."""

    actor: VoteActor
    topsite_id: UUID
    login: str = ""
    char_id: int = 0


def player_id_for(cipher: IFieldCipher, user_id: UUID, topsite_id: UUID) -> str:
    """Identificador opaco e estável do jogador para topsites que votam por ``player_id``.

    HMAC com a chave do painel: o topsite não aprende o UUID e o jogador não forja o de outro.
    """

    return cipher.hmac_hex(f"vote:{user_id}:{topsite_id}")[:32]


def _template_values(site: TopsiteConfig, player_id: str, ip: str | None) -> dict:
    return {
        "api_key": site.api_key,
        "server_id": _provider(site).clean_server_id(site.server_id),
        "username": site.username,
        "ip": ip or "",
        "player_id": player_id,
        "hours": site.cooldown_hours,
    }


def _provider(site: TopsiteConfig) -> TopsiteProvider:
    return get_provider(site.provider) or PROVIDERS["custom"]


def build_vote_url(site: TopsiteConfig, player_id: str) -> str:
    """Link público de voto: o modelo da equipe ou o do provedor, sem chave de API."""

    template = site.vote_url or _provider(site).vote_url
    values = _template_values(site, player_id, None)
    values["api_key"] = ""
    return render_url(template, values)


def mask_secret(url: str, secret: str) -> str:
    """Esconde a chave de API em URLs exibidas à equipe."""

    if not secret:
        return url
    from urllib.parse import quote

    return url.replace(quote(secret, safe=""), "***").replace(secret, "***")


def check_vote(
    site: TopsiteConfig,
    *,
    player_id: str,
    ip: str | None,
    checker: IVoteCheckGateway,
    timeout: int,
) -> tuple[VoteCheckResult, int, str, str]:
    """Consulta o topsite e interpreta a resposta.

    Devolve ``(resultado, status_http, url_montada, corpo)``. Erro de rede, timeout ou status
    5xx viram ``VoteCheckResult(None, ...)``; a decisão de bloquear fica com o chamador.
    """

    provider = _provider(site)
    template = site.check_url or provider.check_url
    if not template:
        raise InvalidVoteConfigError("Informe a URL de conferência do topsite.")
    url = render_url(template, _template_values(site, player_id, ip))
    if not url.lower().startswith(("http://", "https://")):
        raise InvalidVoteConfigError("A URL de conferência deve começar com http:// ou https://.")
    try:
        headers = {"Authorization": provider.auth_header.replace("{api_key}", site.api_key)} if provider.auth_header else None
        response = checker.fetch(url, timeout=timeout, headers=headers)
    except (ConnectionError, TimeoutError, OSError) as exc:
        return VoteCheckResult(None, f"network: {type(exc).__name__}"), 0, url, ""
    if response.status >= 500 or response.status == 0:
        return VoteCheckResult(None, f"http {response.status}"), response.status, url, response.body
    if response.status >= 400:
        return VoteCheckResult(None, f"http {response.status}"), response.status, url, response.body
    result = provider.parse(response.body, site.cooldown_hours, site.success_pattern)
    return result, response.status, url, response.body


def _iso(value: datetime | None) -> str | None:
    return value.isoformat() if value else None


def _public_rewards(rewards: list[dict]) -> list[dict]:
    return [dict(reward) for reward in rewards]


def _claim_row(claim: VoteClaimRecord) -> dict:
    return {
        "id": str(claim.id),
        "kind": claim.kind,
        "topsite": claim.topsite_name,
        "rewards": claim.rewards,
        "delivered_to": claim.delivered_to,
        "created_at": claim.created_at.isoformat(),
    }


def _list_characters(access, lineage, user_id, username) -> list[dict]:
    rows = []
    for account in access.list_accounts(user_id, username):
        for char in lineage.list_characters(account.login):
            rows.append(
                {
                    "login": account.login,
                    "char_id": char.char_id,
                    "name": char.name,
                    "level": char.level,
                    "online": char.online,
                }
            )
    return rows


class GetVotePanelUseCase(UseCase[VoteActor, dict]):
    """Monta a página de votos do jogador: topsites, intervalos, combo, ranking e histórico.

    Não escreve nada. Com entrega ao personagem, lista os personagens das contas acessíveis; se
    o banco do jogo estiver fora, a lista volta vazia e o resgate informa o erro.
    """

    def __init__(
        self,
        votes: IVoteRepository,
        cipher: IFieldCipher,
        access: IAccountAccessService,
        lineage: ILineageGateway,
    ) -> None:
        self._votes = votes
        self._cipher = cipher
        self._access = access
        self._lineage = lineage

    def execute(self, data: VoteActor) -> dict:
        settings = self._votes.get_settings()
        now = now_utc()
        sites = self._votes.list_topsites(enabled_only=True)
        last_by_site = self._votes.last_claims_by_site(data.user_id)
        rows = []
        for site in sites:
            provider = _provider(site)
            last = last_by_site.get(str(site.id))
            release = policy.next_vote_at(last, site.cooldown_hours)
            rows.append(
                {
                    "id": str(site.id),
                    "name": site.name,
                    "provider": site.provider,
                    "homepage": provider.homepage,
                    "banner_url": site.banner_url,
                    "vote_url": build_vote_url(site, player_id_for(self._cipher, data.user_id, site.id)),
                    "cooldown_hours": site.cooldown_hours,
                    "last_vote_at": _iso(last),
                    "next_vote_at": _iso(release) if release and release > now else None,
                    "available": not policy.is_on_cooldown(last, site.cooldown_hours, now),
                    "rewards": _public_rewards(site.rewards),
                }
            )
        combo = None
        if settings.combo_enabled and settings.combo_rewards:
            since = now - timedelta(hours=settings.combo_window_hours)
            claimed = self._votes.claimed_sites_since(data.user_id, since)
            last_combo = self._votes.last_combo_at(data.user_id)
            combo = {
                "window_hours": settings.combo_window_hours,
                "rewards": _public_rewards(settings.combo_rewards),
                "progress": len({str(site.id) for site in sites} & claimed),
                "total": len(sites),
                "claimed": bool(last_combo and last_combo >= since),
            }
        month = policy.month_start(now)
        ranking = self._votes.ranking(month, limit=settings.ranking_size) if settings.ranking_enabled else []
        characters = []
        if settings.delivery_mode == policy.DELIVERY_CHARACTER:
            try:
                characters = _list_characters(self._access, self._lineage, data.user_id, data.username)
            except Exception:  # noqa: BLE001 - o painel continua útil sem o banco do jogo.
                characters = []
        return {
            "enabled": settings.enabled,
            "delivery_mode": settings.delivery_mode,
            "sites": rows,
            "stats": {
                "total": self._votes.count_votes(data.user_id),
                "month": self._votes.count_votes(data.user_id, since=month),
                "available": sum(1 for row in rows if row["available"]),
            },
            "combo": combo,
            "ranking": ranking,
            "history": [_claim_row(claim) for claim in self._votes.list_claims(data.user_id, limit=20)],
            "characters": characters,
            "server_time": now.isoformat(),
        }


class ClaimVoteUseCase(UseCase[ClaimVoteInput, dict]):
    """Confere o voto no topsite e entrega as recompensas uma única vez por intervalo.

    Ordem: valida configuração, intervalo do jogador e do IP, e o personagem; consulta o topsite
    fora da transação; depois trava o jogador, revalida o intervalo, registra o resgate, sorteia e
    concede. Moedas, saldo e fichas vão para a carteira; itens vão para a bag do painel ou, na
    entrega ao personagem, para o jogo (``items_delayed``) como último passo, com ``delivery_id``
    estável por resgate para que o dialeto não duplique. Uma falha na entrega desfaz o resgate.
    """

    def __init__(
        self,
        votes: IVoteRepository,
        checker: IVoteCheckGateway,
        cipher: IFieldCipher,
        access: IAccountAccessService,
        lineage: ILineageGateway,
        bags: IBagRepository,
        wallets: IWalletRepository,
        unit_of_work: UnitOfWork,
    ) -> None:
        self._votes = votes
        self._checker = checker
        self._cipher = cipher
        self._access = access
        self._lineage = lineage
        self._bags = bags
        self._wallets = wallets
        self._unit_of_work = unit_of_work

    def _assert_window(self, site: TopsiteConfig, actor: VoteActor, settings: VoteSettingsData, now: datetime):
        last = self._votes.last_claims_by_site(actor.user_id).get(str(site.id))
        if policy.is_on_cooldown(last, site.cooldown_hours, now):
            raise VoteCooldownError(
                details={"next_vote_at": _iso(policy.next_vote_at(last, site.cooldown_hours))}
            )
        if settings.ip_lock and actor.ip:
            other = self._votes.last_ip_claim_at(site.id, actor.ip, exclude_user_id=actor.user_id)
            if policy.is_on_cooldown(other, site.cooldown_hours, now):
                raise VoteIpInUseError(
                    details={"next_vote_at": _iso(policy.next_vote_at(other, site.cooldown_hours))}
                )

    def _character(self, data: ClaimVoteInput):
        if not data.login or not data.char_id:
            raise InvalidVoteConfigError("Escolha o personagem que vai receber a recompensa.")
        if not self._access.can_access(data.actor.user_id, data.actor.username, data.login):
            raise AuthorizationError()
        char = self._lineage.get_character(data.login, data.char_id)
        if char is None:
            raise EntityNotFoundError("Personagem não encontrado nesta conta.")
        if char.online and not self._lineage.allows_online_delivery():
            from apps.server.domain.exceptions import CharacterOfflineRequiredError

            raise CharacterOfflineRequiredError()
        return char

    def _deliver(self, user, rewards: list[dict], label: str, character, pending: list[tuple[dict, str]], claim_id):
        if not rewards:
            return
        to_game = [reward for reward in rewards if character is not None and reward["kind"] == "item"]
        to_panel = [reward for reward in rewards if reward not in to_game]
        if to_panel:
            grant_rewards(user, to_panel, label, wallets=self._wallets, bags=self._bags)
        for index, reward in enumerate(to_game):
            pending.append((reward, f"vote-{claim_id}-{index}"))

    def execute(self, data: ClaimVoteInput) -> dict:
        settings = self._votes.get_settings()
        if not settings.enabled:
            raise VoteDisabledError()
        site = self._votes.get_topsite(data.topsite_id, enabled_only=True)
        if site is None:
            raise TopsiteNotFoundError()
        now = now_utc()
        self._assert_window(site, data.actor, settings, now)
        character = None
        if settings.delivery_mode == policy.DELIVERY_CHARACTER:
            character = self._character(data)
        player_id = player_id_for(self._cipher, data.actor.user_id, site.id)
        if _provider(site).identity == "ip" and not data.actor.ip:
            raise VoteCheckUnavailableError()
        result, status, url, body = check_vote(
            site, player_id=player_id, ip=data.actor.ip, checker=self._checker, timeout=settings.check_timeout
        )
        if not result.voted:
            # Fica no log do backend para a equipe comparar o IP conferido com o do jogador
            # (proxy/CDN na frente do painel troca o IP) e ver a resposta crua do topsite.
            logger.warning(
                "vote check refused",
                extra={
                    "event": "vote.check_refused",
                    "topsite": site.name,
                    "provider": site.provider,
                    "user_id": data.actor.user_id,
                    "client_ip": data.actor.ip,
                    "check_status": status,
                    "check_detail": result.detail,
                    "check_url": mask_secret(url, site.api_key),
                    "check_body": mask_secret(body[:SNIPPET_LIMIT], site.api_key),
                },
            )
        if result.voted is None:
            raise VoteCheckUnavailableError()
        if not result.voted:
            identity = _provider(site).identity
            raise VoteNotConfirmedError(details={"ip": data.actor.ip} if identity == "ip" else {})

        delivered_to = character.name if character is not None else policy.DELIVERY_BAG
        granted: list[dict] = []
        combo_granted: list[dict] | None = None
        pending: list[tuple[dict, str]] = []
        with self._unit_of_work:
            user = self._votes.lock_user(data.actor.user_id)
            self._assert_window(site, data.actor, settings, now_utc())
            granted = policy.roll_rewards(site.rewards)
            claim = self._votes.create_claim(
                user,
                kind=KIND_VOTE,
                topsite_id=site.id,
                ip=data.actor.ip,
                rewards=granted,
                delivered_to=delivered_to,
            )
            self._deliver(user, granted, f"Vote {site.name}", character, pending, claim.id)
            if settings.combo_enabled and settings.combo_rewards:
                since = now - timedelta(hours=settings.combo_window_hours)
                active = [str(row.id) for row in self._votes.list_topsites(enabled_only=True)]
                last_combo = self._votes.last_combo_at(data.actor.user_id)
                if policy.combo_completed(active, self._votes.claimed_sites_since(data.actor.user_id, since)) and (
                    last_combo is None or last_combo < since
                ):
                    combo_granted = policy.roll_rewards(settings.combo_rewards)
                    combo = self._votes.create_claim(
                        user,
                        kind=KIND_COMBO,
                        topsite_id=None,
                        ip=data.actor.ip,
                        rewards=combo_granted,
                        delivered_to=delivered_to,
                    )
                    self._deliver(user, combo_granted, "Vote combo", character, pending, combo.id)
            # O jogo confirma na própria conexão: a entrega é o último passo, depois de toda
            # escrita do painel que ainda pode falhar.
            for reward, delivery_id in pending:
                self._lineage.deposit_item(
                    character.name,
                    reward["item_id"],
                    int(reward["quantity"]),
                    int(reward.get("enchant", 0)),
                    delivery_id,
                )
        panel = GetVotePanelUseCase(self._votes, self._cipher, self._access, self._lineage).execute(data.actor)
        return {"granted": granted, "combo": combo_granted, "delivered_to": delivered_to, "panel": panel}


# --------------------------------------------------------------------------- staff


URL_ERRORS = {
    "vote_url": "O link de voto deve começar com http:// ou https://.",
    "check_url": "A URL de conferência deve começar com http:// ou https://.",
    "banner_url": "O banner deve ser um endereço http://, https:// ou um caminho iniciado por /.",
}


def _validate_url(value, *, key: str, allow_relative: bool = False) -> str:
    text = str(value or "").strip()
    if not text:
        return ""
    if len(text) > 500:
        raise InvalidVoteConfigError("URL muito longa (máximo de 500 caracteres).")
    if text.lower().startswith(("http://", "https://")) or (allow_relative and text.startswith("/")):
        return text
    raise InvalidVoteConfigError(URL_ERRORS[key])


def _bounded_int(value, *, low: int, high: int, message: str) -> int:
    try:
        number = int(value)
    except (TypeError, ValueError):
        raise InvalidVoteConfigError(message) from None
    if not low <= number <= high:
        raise InvalidVoteConfigError(message)
    return number


PLAYER_MARKERS = ("{ip}", "{player_id}")


def clean_topsite(values: dict, *, partial: bool = False) -> dict:
    """Valida o payload da equipe e devolve só os campos aceitos.

    Campos de URL aceitam marcadores ``{api_key}``, ``{server_id}``, ``{username}``, ``{ip}``,
    ``{player_id}`` e ``{hours}``. ``api_key`` vazio em edição mantém a chave salva.
    """

    cleaned: dict = {}
    if not partial or "provider" in values:
        provider = str(values.get("provider") or "").strip()
        if provider not in PROVIDERS:
            raise InvalidVoteConfigError("Provedor de topsite desconhecido.")
        cleaned["provider"] = provider
    if not partial or "name" in values:
        name = str(values.get("name") or "").strip()
        if not 1 <= len(name) <= 80:
            raise InvalidVoteConfigError("Informe o nome do topsite (até 80 caracteres).")
        cleaned["name"] = name
    if "enabled" in values or not partial:
        cleaned["enabled"] = bool(values.get("enabled", True))
    if "position" in values or not partial:
        cleaned["position"] = _bounded_int(
            0 if values.get("position") in (None, "") else values.get("position"), low=0, high=9999, message="Ordem inválida."
        )
    if "cooldown_hours" in values or not partial:
        cleaned["cooldown_hours"] = _bounded_int(
            12 if values.get("cooldown_hours") in (None, "") else values.get("cooldown_hours"),
            low=policy.MIN_COOLDOWN_HOURS,
            high=policy.MAX_COOLDOWN_HOURS,
            message="O intervalo deve ficar entre 1 e 168 horas.",
        )
    for key in ("vote_url", "check_url"):
        if key in values or not partial:
            cleaned[key] = _validate_url(values.get(key), key=key)
    if "banner_url" in values or not partial:
        cleaned["banner_url"] = _validate_url(values.get("banner_url"), key="banner_url", allow_relative=True)
    for key, limit in (("server_id", 120), ("username", 120), ("success_pattern", 300)):
        if key in values or not partial:
            text = str(values.get(key) or "").strip()
            if len(text) > limit:
                raise InvalidVoteConfigError("Valor muito longo para o topsite.")
            cleaned[key] = text
    if str(values.get("api_key") or "").strip():
        cleaned["api_key"] = str(values["api_key"]).strip()[:300]
    elif values.get("clear_api_key"):
        cleaned["api_key"] = ""
    if "rewards" in values or not partial:
        cleaned["rewards"] = validate_vote_rewards(values.get("rewards") or [])
    check_url = cleaned.get("check_url")
    if check_url and not any(marker in check_url for marker in PLAYER_MARKERS):
        # Sem {ip}/{player_id} a API responde pelo servidor inteiro (ex.: /votes do Hopzone)
        # e nunca confirma o voto de um jogador.
        raise InvalidVoteConfigError(
            "A URL de conferência precisa identificar o jogador com {ip} ou {player_id}."
        )
    if cleaned.get("provider") == "custom" and not partial and not cleaned.get("check_url"):
        raise InvalidVoteConfigError("Informe a URL de conferência do topsite.")
    return cleaned


def staff_topsite_row(site: TopsiteConfig, overview: dict | None = None) -> dict:
    """Representação para a equipe: chave nunca sai, só ``has_api_key`` e pendências."""

    provider = _provider(site)
    values = {
        "api_key": site.api_key,
        "server_id": site.server_id,
        "username": site.username,
    }
    missing = missing_fields(provider, values)
    if not (site.check_url or provider.check_url):
        missing.append("check_url")
    if not (site.vote_url or provider.vote_url):
        missing.append("vote_url")
    return {
        "id": str(site.id),
        "name": site.name,
        "provider": site.provider,
        "enabled": site.enabled,
        "position": site.position,
        "cooldown_hours": site.cooldown_hours,
        "banner_url": site.banner_url,
        "vote_url": site.vote_url,
        "check_url": site.check_url,
        "success_pattern": site.success_pattern,
        "server_id": site.server_id,
        "username": site.username,
        "has_api_key": bool(site.api_key),
        "rewards": site.rewards,
        "missing": missing,
        "stats": (overview or {}).get(str(site.id), {"today": 0, "month": 0, "total": 0}),
    }


def settings_row(settings: VoteSettingsData) -> dict:
    return {
        "enabled": settings.enabled,
        "delivery_mode": settings.delivery_mode,
        "ip_lock": settings.ip_lock,
        "check_timeout": settings.check_timeout,
        "combo_enabled": settings.combo_enabled,
        "combo_window_hours": settings.combo_window_hours,
        "combo_rewards": settings.combo_rewards,
        "ranking_enabled": settings.ranking_enabled,
        "ranking_size": settings.ranking_size,
    }


class GetVoteConfigUseCase(UseCase[None, dict]):
    """Configuração completa para o painel da equipe: ajustes, topsites, catálogo e números."""

    def __init__(self, votes: IVoteRepository) -> None:
        self._votes = votes

    def execute(self, data: None = None) -> dict:
        now = now_utc()
        day = now.replace(hour=0, minute=0, second=0, microsecond=0)
        overview = self._votes.staff_overview(day_start=day, month_start=policy.month_start(now))
        sites = self._votes.list_topsites()
        totals = {"today": 0, "month": 0, "total": 0}
        for row in overview.values():
            for key in totals:
                totals[key] += int(row.get(key, 0))
        return {
            "settings": settings_row(self._votes.get_settings()),
            "topsites": [staff_topsite_row(site, overview) for site in sites],
            "providers": list(provider_catalog()),
            "totals": totals,
            "ranking": self._votes.ranking(policy.month_start(now), limit=10),
        }


class SaveVoteSettingsUseCase(UseCase[dict, dict]):
    """Valida e grava a configuração global do vote."""

    def __init__(self, votes: IVoteRepository) -> None:
        self._votes = votes

    def execute(self, data: dict) -> dict:
        current = self._votes.get_settings()
        values = {**settings_row(current), **{key: value for key, value in data.items() if key in settings_row(current)}}
        if values["delivery_mode"] not in policy.DELIVERY_MODES:
            raise InvalidVoteConfigError("Modo de entrega inválido.")
        cleaned = {
            "enabled": bool(values["enabled"]),
            "delivery_mode": values["delivery_mode"],
            "ip_lock": bool(values["ip_lock"]),
            "check_timeout": _bounded_int(
                values["check_timeout"], low=2, high=30, message="O tempo limite deve ficar entre 2 e 30 segundos."
            ),
            "combo_enabled": bool(values["combo_enabled"]),
            "combo_window_hours": _bounded_int(
                values["combo_window_hours"],
                low=policy.MIN_COOLDOWN_HOURS,
                high=policy.MAX_COOLDOWN_HOURS,
                message="A janela do combo deve ficar entre 1 e 168 horas.",
            ),
            "combo_rewards": validate_vote_rewards(values["combo_rewards"] or []),
            "ranking_enabled": bool(values["ranking_enabled"]),
            "ranking_size": _bounded_int(
                values["ranking_size"], low=3, high=50, message="O ranking deve mostrar de 3 a 50 jogadores."
            ),
        }
        if cleaned["combo_enabled"] and not cleaned["combo_rewards"]:
            raise InvalidVoteConfigError("Informe ao menos uma recompensa.")
        return settings_row(self._votes.save_settings(cleaned))


@dataclass(frozen=True, slots=True)
class SaveTopsiteInput:
    """Criação (``topsite_id`` vazio) ou edição parcial de um topsite."""

    values: dict
    topsite_id: UUID | None = None


class SaveTopsiteUseCase(UseCase[SaveTopsiteInput, dict]):
    """Cria ou edita um topsite com validação de provedor, URLs, intervalo e recompensas."""

    def __init__(self, votes: IVoteRepository) -> None:
        self._votes = votes

    def execute(self, data: SaveTopsiteInput) -> dict:
        if data.topsite_id is None:
            site = self._votes.create_topsite(clean_topsite(data.values))
        else:
            current = self._votes.get_topsite(data.topsite_id)
            if current is None:
                raise TopsiteNotFoundError()
            cleaned = clean_topsite(data.values, partial=True)
            provider = cleaned.get("provider", current.provider)
            check_url = cleaned.get("check_url", current.check_url)
            if provider == "custom" and not check_url:
                raise InvalidVoteConfigError("Informe a URL de conferência do topsite.")
            site = self._votes.update_topsite(data.topsite_id, cleaned)
            if site is None:
                raise TopsiteNotFoundError()
        return staff_topsite_row(site)


class DeleteTopsiteUseCase(UseCase[UUID, None]):
    """Remove o topsite; o histórico de resgates fica preservado sem o vínculo."""

    def __init__(self, votes: IVoteRepository) -> None:
        self._votes = votes

    def execute(self, data: UUID) -> None:
        if not self._votes.delete_topsite(data):
            raise TopsiteNotFoundError()


@dataclass(frozen=True, slots=True)
class DiagnoseTopsiteInput:
    """Conferência de diagnóstico feita pela equipe com um IP escolhido."""

    topsite_id: UUID
    ip: str
    user_id: UUID


class DiagnoseTopsiteUseCase(UseCase[DiagnoseTopsiteInput, dict]):
    """Executa a conferência real no topsite sem conceder nada.

    Devolve a URL com a chave mascarada, o status, a leitura e um trecho do corpo para a equipe
    ajustar provedor, URL ou padrão de sucesso.
    """

    def __init__(self, votes: IVoteRepository, checker: IVoteCheckGateway, cipher: IFieldCipher) -> None:
        self._votes = votes
        self._checker = checker
        self._cipher = cipher

    def execute(self, data: DiagnoseTopsiteInput) -> dict:
        site = self._votes.get_topsite(data.topsite_id)
        if site is None:
            raise TopsiteNotFoundError()
        settings = self._votes.get_settings()
        result, status, url, body = check_vote(
            site,
            player_id=player_id_for(self._cipher, data.user_id, site.id),
            ip=data.ip,
            checker=self._checker,
            timeout=settings.check_timeout,
        )
        return {
            "voted": result.voted,
            "detail": result.detail,
            "status": status,
            "url": mask_secret(url, site.api_key),
            "body": mask_secret(body[:SNIPPET_LIMIT], site.api_key),
        }


class ListVoteClaimsUseCase(UseCase[str, list[dict]]):
    """Últimos resgates para auditoria da equipe, com filtro por usuário ou topsite."""

    def __init__(self, votes: IVoteRepository) -> None:
        self._votes = votes

    def execute(self, data: str = "") -> list[dict]:
        return [
            {**_claim_row(claim), "username": claim.username, "ip": claim.ip}
            for claim in self._votes.list_recent_claims(limit=100, query=(data or "").strip()[:80])
        ]
