"""Catálogo plugável dos topsites de Lineage 2 e leitura das respostas de voto.

Cada ``TopsiteProvider`` descreve como montar o link de voto e a URL de conferência e como
interpretar a resposta. Os formatos foram levantados do código público dos sistemas de vote
reward da comunidade (ICPNetwork da L2JBrasil, VDSystem, painéis PHP), não de documentação
oficial: por isso a equipe pode sobrescrever as duas URLs por topsite, e o provedor ``custom``
aceita qualquer API com um padrão de sucesso. Não contém dependências de framework.

Para acrescentar um topsite, declare um ``TopsiteProvider`` em ``PROVIDERS``. Os modelos de
URL aceitam ``{api_key}``, ``{server_id}``, ``{username}``, ``{ip}``, ``{player_id}`` e
``{hours}``; os valores são codificados para URL ao montar.
"""

from __future__ import annotations

import json
import re
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from urllib.parse import quote

PLACEHOLDERS = ("api_key", "server_id", "username", "ip", "player_id", "hours")
TRUTHY = frozenset({"1", "true", "yes", "y", "voted", "completed", "ok", "success"})
VOTE_KEYS = (
    "isvoted",
    "is_voted",
    "hasvoted",
    "has_voted",
    "voted",
    "already_voted",
    "alreadyvoted",
    "vote",
    "status",
    "result",
)


@dataclass(frozen=True, slots=True)
class VoteCheckResult:
    """Leitura de uma conferência de voto.

    ``voted`` é ``True`` quando o topsite confirma um voto válido dentro do intervalo, ``False``
    quando nega, e ``None`` quando a resposta é ilegível (trate como indisponibilidade, não como
    voto ausente). ``detail`` resume o motivo para a equipe, sem segredos.
    """

    voted: bool | None
    detail: str = ""


@dataclass(frozen=True, slots=True)
class TopsiteProvider:
    """Contrato de um topsite: URLs, campos exigidos e leitura da resposta.

    ``identity`` informa o que liga o voto ao jogador: ``ip`` (o topsite registra o IP de quem
    votou) ou ``player_id`` (o link de voto carrega um identificador opaco do jogador, como na
    L2JBrasil). ``requires`` lista os campos da configuração que precisam estar preenchidos.
    """

    code: str
    name: str
    homepage: str
    vote_url: str
    check_url: str
    requires: tuple[str, ...] = ()
    identity: str = "ip"
    parser: Callable[[str, int], VoteCheckResult] | None = field(default=None, compare=False)
    server_id_cleaner: Callable[[str], str] | None = field(default=None, compare=False)
    # Cabeçalho Authorization da conferência (modelo com marcadores), para APIs que não
    # aceitam a chave na URL, como o 4TOP (``Bearer {api_key}``).
    auth_header: str = ""

    def clean_server_id(self, value: str) -> str:
        """Normaliza o ID colado pela equipe (ex.: ``107905/1`` ou o link inteiro do Hopzone)."""

        text = str(value or "").strip()
        return self.server_id_cleaner(text) if self.server_id_cleaner and text else text

    def parse(self, body: str, hours: int, success_pattern: str = "") -> VoteCheckResult:
        """Interpreta o corpo da resposta usando o padrão da equipe ou o leitor do provedor."""

        if success_pattern:
            return match_pattern(body, success_pattern)
        if self.parser is not None:
            return self.parser(body, hours)
        return parse_generic(body, hours)


def _truthy(value) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return value > 0
    return str(value).strip().lower() in TRUTHY


_EXPLICIT_VOTE_KEYS = frozenset(VOTE_KEYS) - {"status", "result"}


def _api_error(payload) -> str:
    """Erro declarado pela API (``{"status": "error", "error": "Invalid token"}``).

    Sem isto o ``status: "error"`` seria lido como "não votou" e o jogador veria a mensagem
    de voto não confirmado quando o problema é a chave de API ou o servidor do topsite.
    Um texto em ``error``/``errorMsg``/``response_error`` sempre vence (o HotServers manda
    ``has_voted: false`` junto do erro). ``status: "error"`` só conta sem chave explícita de
    voto (``voted``, ``isVoted``...).
    """

    if not isinstance(payload, dict):
        return ""
    lowered = {str(key).lower(): value for key, value in payload.items()}
    for key in ("error", "errormsg", "response_error"):
        value = lowered.get(key)
        if value in (None, False, 0) or isinstance(value, (dict, list)):
            continue
        text = str(value).strip()
        if text and text.lower() not in {"false", "0", "none", "null", "ok"}:
            return text
    if any(key in lowered for key in _EXPLICIT_VOTE_KEYS):
        return ""
    if str(lowered.get("status", "")).strip().lower() == "error":
        return str(lowered.get("message") or "error")
    return ""


def _hopzone_net_server_id(value: str) -> str:
    """Aceita ``107905``, ``107905/1`` ou o link ``.../site/vote/107905/1`` e devolve ``107905``."""

    match = re.search(r"vote/(\d+)", value) or re.search(r"\d+", value)
    return match.group(1) if match and match.groups() else (match.group(0) if match else value)


def _find_vote_flag(payload, depth: int = 0):
    """Procura recursivamente a primeira chave conhecida de voto e devolve seu valor."""

    if depth > 6:
        return None
    if isinstance(payload, dict):
        lowered = {str(key).lower(): value for key, value in payload.items()}
        for key in VOTE_KEYS:
            if key in lowered and not isinstance(lowered[key], (dict, list)):
                return lowered[key]
        for value in payload.values():
            if isinstance(value, (dict, list)):
                found = _find_vote_flag(value, depth + 1)
                if found is not None:
                    return found
    if isinstance(payload, list) and payload:
        return _find_vote_flag(payload[-1], depth + 1)
    return None


def parse_generic(body: str, hours: int = 12) -> VoteCheckResult:
    """Lê respostas JSON com ``isVoted``/``voted``/``status`` ou texto puro ``TRUE``/``1``."""

    text = (body or "").strip()
    if not text:
        return VoteCheckResult(None, "empty response")
    try:
        payload = json.loads(text)
    except ValueError:
        payload = None
    if payload is None:
        token = text.splitlines()[0].strip().strip('"').lower()
        if token in TRUTHY:
            return VoteCheckResult(True, "text")
        if token in {"0", "false", "no", "n", "-1", "not voted", "notvoted"}:
            return VoteCheckResult(False, "text")
        return VoteCheckResult(None, "unrecognized text")
    if isinstance(payload, (bool, int, float, str)):
        return VoteCheckResult(_truthy(payload), "scalar")
    error = _api_error(payload)
    if error:
        return VoteCheckResult(None, error[:120])
    flag = _find_vote_flag(payload)
    if flag is None:
        error = isinstance(payload, dict) and (payload.get("error") or payload.get("errorMsg"))
        return VoteCheckResult(None if error else False, str(error or "no vote flag")[:120])
    return VoteCheckResult(_truthy(flag), "json")


def parse_l2jbrasil(body: str, hours: int = 12) -> VoteCheckResult:
    """Lê ``{"vote": [{"status": "1", "hours_since_vote": "3", ...}]}`` da L2JBrasil.

    Formato do sistema oficial ICPNetwork: o último voto precisa ter ``status == "1"`` e menos
    horas desde o voto que o intervalo configurado.
    """

    try:
        payload = json.loads((body or "").strip())
    except ValueError:
        return parse_generic(body, hours)
    if not isinstance(payload, dict):
        return parse_generic(body, hours)
    votes = payload.get("vote")
    if votes is None:
        return VoteCheckResult(False, "no vote")
    if isinstance(votes, dict):
        votes = list(votes.values()) if not {"status", "date"} & set(votes) else [votes]
    if not isinstance(votes, list) or not votes:
        return VoteCheckResult(False, "no vote")
    last = votes[-1] if isinstance(votes[-1], dict) else {}
    if str(last.get("status", "")).strip() != "1":
        return VoteCheckResult(False, "status")
    try:
        since = float(last.get("hours_since_vote", 0) or 0)
    except (TypeError, ValueError):
        since = 0
    if since >= hours:
        return VoteCheckResult(False, "expired")
    return VoteCheckResult(True, "json")


def match_pattern(body: str, pattern: str) -> VoteCheckResult:
    """Confere a resposta com o padrão da equipe.

    ``json:caminho=valor`` lê um caminho com pontos (``result.isVoted=true``); qualquer outro
    texto é uma expressão regular procurada no corpo, sem diferenciar maiúsculas.
    """

    text = body or ""
    if pattern.startswith("json:"):
        expression = pattern[5:]
        path, _, expected = expression.partition("=")
        try:
            node = json.loads(text)
        except ValueError:
            return VoteCheckResult(None, "invalid json")
        for part in [segment for segment in path.strip().split(".") if segment]:
            if isinstance(node, list):
                try:
                    node = node[int(part)]
                except (ValueError, IndexError):
                    return VoteCheckResult(False, "path")
            elif isinstance(node, dict) and part in node:
                node = node[part]
            else:
                return VoteCheckResult(False, "path")
        if expected:
            return VoteCheckResult(str(node).strip().lower() == expected.strip().lower(), "json path")
        return VoteCheckResult(_truthy(node), "json path")
    try:
        return VoteCheckResult(re.search(pattern, text, re.IGNORECASE) is not None, "pattern")
    except re.error:
        return VoteCheckResult(None, "invalid pattern")


def render_url(template: str, values: dict[str, object]) -> str:
    """Substitui os marcadores conhecidos pelo valor codificado; mantém o resto do texto."""

    def replace(match: re.Match) -> str:
        key = match.group(1)
        return quote(str(values.get(key, "") or ""), safe="")

    return re.sub(r"\{(" + "|".join(PLACEHOLDERS) + r")\}", replace, template or "")


def missing_fields(provider: TopsiteProvider, values: dict[str, object]) -> list[str]:
    """Campos exigidos pelo provedor que ainda estão vazios na configuração."""

    return [name for name in provider.requires if not str(values.get(name) or "").strip()]


PROVIDERS: dict[str, TopsiteProvider] = {
    provider.code: provider
    for provider in (
        TopsiteProvider(
            code="l2jbrasil",
            name="Top L2JBrasil",
            homepage="https://top.l2jbrasil.com/",
            vote_url="https://top.l2jbrasil.com/index.php?a=in&u={username}&player_id={player_id}",
            check_url=(
                "https://top.l2jbrasil.com/votesystem/?hours={hours}&player_id={player_id}"
                "&username={username}&type=json"
            ),
            requires=("username",),
            identity="player_id",
            parser=parse_l2jbrasil,
        ),
        TopsiteProvider(
            code="l2topzone",
            name="L2Topzone",
            homepage="https://l2topzone.com/",
            vote_url="https://l2topzone.com/vote/id/{server_id}",
            check_url="https://api.l2topzone.com/v1/vote?token={api_key}&ip={ip}",
            requires=("api_key",),
        ),
        TopsiteProvider(
            code="hopzone_net",
            name="Hopzone.net",
            homepage="https://l2.hopzone.net/",
            # O Hopzone trocou /lineage2/vote/{id} (hoje 404) por /site/vote/{id}/1.
            vote_url="https://l2.hopzone.net/site/vote/{server_id}/1",
            # /lineage2/votes (plural) é o total do servidor; a conferência por jogador é /vote.
            check_url="https://api.hopzone.net/lineage2/vote?token={api_key}&ip_address={ip}",
            requires=("api_key",),
            server_id_cleaner=_hopzone_net_server_id,
        ),
        TopsiteProvider(
            code="hopzone_eu",
            name="Hopzone.eu",
            homepage="https://hopzone.eu/",
            vote_url="https://hopzone.eu/vote/{server_id}",
            check_url="https://api.hopzone.eu/v1/?api_key={api_key}&ip={ip}&type=json",
            requires=("api_key",),
        ),
        TopsiteProvider(
            code="itopz",
            name="iTopZ",
            homepage="https://itopz.com/",
            vote_url="https://itopz.com/vote/{server_id}",
            check_url="https://itopz.com/check/{api_key}/{server_id}/{ip}",
            requires=("api_key", "server_id"),
        ),
        TopsiteProvider(
            code="l2votes",
            name="L2Votes",
            homepage="https://www.l2votes.com/",
            vote_url="https://www.l2votes.com/vote/{server_id}",
            check_url="https://www.l2votes.com/api.php?apiKey={api_key}&ip={ip}",
            requires=("api_key",),
        ),
        TopsiteProvider(
            code="l2top_co",
            name="L2Top.co",
            homepage="https://l2top.co/",
            vote_url="https://l2top.co/vote/server/{server_id}",
            check_url="https://l2top.co/reward/VoteCheck.php?id={server_id}&ip={ip}",
            requires=("server_id",),
        ),
        TopsiteProvider(
            code="hotservers",
            name="HotServers",
            homepage="https://hotservers.org/",
            vote_url="https://hotservers.org/l2-servers/server-{server_id}/vote",
            check_url="https://hotservers.org/api/servers/{server_id}/voteCheck?api_token={api_key}&ip_address={ip}",
            requires=("api_key", "server_id"),
        ),
        TopsiteProvider(
            code="l2rankzone",
            name="L2RankZone",
            homepage="https://l2rankzone.com/",
            vote_url="https://l2rankzone.com/lineage2-servers/server/{server_id}/vote",
            check_url="https://l2rankzone.com/api/vote-reward?apiKey={api_key}&ip={ip}",
            requires=("api_key",),
        ),
        TopsiteProvider(
            code="l2topgameserver",
            name="L2 TopGameServer",
            homepage="https://l2.topgameserver.net/",
            vote_url="https://l2.topgameserver.net/lineage/vote/{server_id}",
            check_url="https://l2.topgameserver.net/lineage/VoteApi/API_KEY={api_key}/getData/{ip}",
            requires=("api_key",),
        ),
        TopsiteProvider(
            code="l2network",
            name="L2Network",
            homepage="https://l2network.eu/",
            vote_url="https://l2network.eu/index.php?a=in&u={username}",
            check_url="https://l2network.eu/index.php?a=in&u={username}&ipc={ip}",
            requires=("username",),
        ),
        TopsiteProvider(
            code="top4teambr",
            name="Top 4TeamBR",
            homepage="https://top.4teambr.com/",
            vote_url="https://top.4teambr.com/index.php?a=in&u={username}",
            check_url="https://top.4teambr.com/api.php?name={username}&ip={ip}",
            requires=("username", "api_key"),
            auth_header="Bearer {api_key}",
        ),
        TopsiteProvider(
            code="custom",
            name="Personalizado",
            homepage="",
            vote_url="",
            check_url="",
            requires=(),
        ),
    )
}


def get_provider(code: str) -> TopsiteProvider | None:
    """Provedor do catálogo pelo código, ou ``None`` quando desconhecido."""

    return PROVIDERS.get(code)


def provider_catalog() -> Iterable[dict]:
    """Descrição pública do catálogo para o configurador da equipe."""

    for provider in PROVIDERS.values():
        yield {
            "code": provider.code,
            "name": provider.name,
            "homepage": provider.homepage,
            "vote_url": provider.vote_url,
            "check_url": provider.check_url,
            "requires": list(provider.requires),
            "identity": provider.identity,
        }
