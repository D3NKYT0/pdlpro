"""Fluxo HTTP do vote reward com o topsite simulado na fronteira (urlopen)."""

import json
from datetime import timedelta
from email.message import Message
from urllib.error import URLError

import pytest
from django.conf import settings
from django.contrib.auth import get_user_model
from django.test import override_settings
from rest_framework.test import APIClient

from apps.games.infrastructure.models import BagItem
from apps.server.domain.gateways import ILineageGateway
from apps.server.infrastructure.null_gateway import NullLineageGateway
from apps.vote.application import use_cases
from apps.vote.infrastructure import http_gateway
from apps.vote.infrastructure.models import Topsite, VoteClaim, VoteSettings
from common.di.bootstrap import DependencyInjection

User = get_user_model()
TOPSITES = "/api/v1/staff/vote/topsites/"


class FakeResponse:
    def __init__(self, body: str, status: int = 200):
        self._body = body.encode()
        self.status = status
        self.headers = Message()
        self.headers["Content-Type"] = "application/json; charset=utf-8"

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def read(self, limit=-1):
        return self._body


class Topsite_:
    """Topsite falso: guarda as URLs consultadas e responde o corpo configurado."""

    def __init__(self):
        self.calls = []
        self.auth = []
        self.body = '{"isVoted": true}'
        self.error = None

    def __call__(self, request, timeout=None):
        self.calls.append((request.full_url, timeout, request.get_header("User-agent")))
        self.auth.append(request.get_header("Authorization"))
        if self.error:
            raise self.error
        return FakeResponse(self.body)


@pytest.fixture
def topsite(monkeypatch):
    fake = Topsite_()
    monkeypatch.setattr(http_gateway, "urlopen", fake)
    return fake


@pytest.fixture
def player(db):
    return User.objects.create_user(username="voter", email="voter@pdl.dev", password="Secret123")


@pytest.fixture
def staff(db):
    return User.objects.create_user(
        username="boss", email="boss@pdl.dev", password="Secret123", is_staff=True, role=User.Role.ADMIN
    )


def client_for(user, ip="203.0.113.7"):
    api = APIClient(REMOTE_ADDR=ip)
    api.force_authenticate(user=user)
    return api


def make_site(**extra):
    values = {
        "name": "L2Topzone",
        "provider": "l2topzone",
        "vote_url": "https://l2topzone.com/vote/id/99",
        "cooldown_hours": 12,
        "rewards": [{"kind": "tokens", "quantity": 5}],
        "_api_key": "secret-token",
    }
    values.update(extra)
    api_key = values.pop("_api_key")
    from apps.vote.infrastructure.repositories import DjangoVoteRepository
    from common.crypto import IFieldCipher

    repo = DjangoVoteRepository(DependencyInjection.root().resolve(IFieldCipher))
    site = repo.create_topsite({**use_cases.clean_topsite(values), "api_key": api_key})
    return Topsite.objects.get(id=site.id)


def claim(api, site, **payload):
    return api.post(f"/api/v1/customer/vote/{site.id}/claim/", payload, format="json")


@pytest.mark.django_db
def test_panel_lists_active_sites_with_vote_link_and_rewards(player, topsite):
    site = make_site()
    make_site(name="Off", enabled=False)
    response = client_for(player).get("/api/v1/customer/vote/")
    assert response.status_code == 200, response.data
    assert [row["name"] for row in response.data["sites"]] == ["L2Topzone"]
    row = response.data["sites"][0]
    assert row["id"] == str(site.id)
    assert row["vote_url"] == "https://l2topzone.com/vote/id/99"
    assert row["available"] is True
    assert row["rewards"] == [{"kind": "tokens", "quantity": 5, "chance": 100}]
    assert "api_key" not in json.dumps(response.data)
    assert topsite.calls == []


@pytest.mark.django_db
def test_claim_confirms_vote_by_ip_grants_once_and_starts_cooldown(player, topsite):
    site = make_site()
    api = client_for(player)
    response = claim(api, site)
    assert response.status_code == 200, response.data
    assert response.data["granted"] == [{"kind": "tokens", "quantity": 5}]
    assert response.data["delivered_to"] == "bag"
    url, timeout, agent = topsite.calls[0]
    assert url == "https://api.l2topzone.com/v1/vote?token=secret-token&ip=203.0.113.7"
    assert timeout == 8 and "PDL-VoteReward" in agent
    player.refresh_from_db()
    assert player.fichas == 5
    panel = response.data["panel"]
    assert panel["sites"][0]["available"] is False
    assert panel["sites"][0]["next_vote_at"]
    assert panel["stats"] == {"total": 1, "month": 1, "available": 0}
    assert panel["history"][0]["topsite"] == "L2Topzone"

    again = claim(api, site)
    assert again.status_code == 409
    assert again.data["error_code"] == "VOTE_COOLDOWN"
    assert again.data["details"]["next_vote_at"]
    player.refresh_from_db()
    assert player.fichas == 5
    assert VoteClaim.objects.count() == 1
    assert len(topsite.calls) == 1


@pytest.mark.django_db
def test_claim_is_released_after_cooldown(player, topsite, monkeypatch):
    site = make_site(cooldown_hours=6)
    api = client_for(player)
    assert claim(api, site).status_code == 200
    later = use_cases.now_utc() + timedelta(hours=6, minutes=1)
    monkeypatch.setattr(use_cases, "now_utc", lambda: later)
    assert claim(api, site).status_code == 200
    player.refresh_from_db()
    assert player.fichas == 10


@pytest.mark.django_db
def test_unconfirmed_vote_grants_nothing(player, topsite):
    site = make_site()
    topsite.body = '{"ok": true, "result": {"isVoted": false}}'
    response = claim(client_for(player), site)
    assert response.status_code == 400
    assert response.data["error_code"] == "VOTE_NOT_CONFIRMED"
    assert response.data["details"]["ip"] == "203.0.113.7"
    assert VoteClaim.objects.count() == 0
    player.refresh_from_db()
    assert player.fichas == 0


@pytest.mark.django_db
def test_refused_check_is_logged_with_ip_and_masked_response(player, topsite, caplog):
    site = make_site(_api_key="SECRETKEY")
    topsite.body = '{"voted": false, "token": "SECRETKEY"}'
    with caplog.at_level("WARNING", logger="apps.vote.application.use_cases"):
        assert claim(client_for(player), site).status_code == 400
    record = next(row for row in caplog.records if getattr(row, "event", "") == "vote.check_refused")
    assert record.client_ip == "203.0.113.7"
    assert record.check_status == 200
    assert "SECRETKEY" not in record.check_url and "SECRETKEY" not in record.check_body
    assert "203.0.113.7" in record.check_url


@pytest.mark.django_db
@override_settings(TRUSTED_PROXY_COUNT=2, REST_FRAMEWORK={**settings.REST_FRAMEWORK, "NUM_PROXIES": 2})
def test_claim_checks_the_player_ip_behind_cloudflare_and_host_proxy(player, topsite):
    site = make_site()
    api = APIClient(REMOTE_ADDR="172.18.0.5", HTTP_X_FORWARDED_FOR="187.62.77.133, 104.22.182.103, 172.18.0.1")
    api.force_authenticate(user=player)
    assert claim(api, site).status_code == 200
    assert "ip=187.62.77.133" in topsite.calls[0][0]


@pytest.mark.parametrize("failure", ["network", "garbage", "server_error"])
@pytest.mark.django_db
def test_topsite_failure_is_reported_as_unavailable(player, topsite, failure):
    site = make_site()
    if failure == "network":
        topsite.error = URLError("timed out")
    elif failure == "garbage":
        topsite.body = "<html>cloudflare</html>"
    else:
        topsite.error = http_gateway.HTTPError("https://x", 503, "down", {}, None)
    response = claim(client_for(player), site)
    assert response.status_code == 502
    assert response.data["error_code"] == "VOTE_CHECK_UNAVAILABLE"
    assert VoteClaim.objects.count() == 0


@pytest.mark.django_db
def test_same_ip_cannot_claim_on_second_account(player, topsite):
    site = make_site()
    other = User.objects.create_user(username="alt", email="alt@pdl.dev", password="Secret123")
    assert claim(client_for(player), site).status_code == 200
    response = claim(client_for(other), site)
    assert response.status_code == 409
    assert response.data["error_code"] == "VOTE_IP_IN_USE"
    # Outro IP passa, e a trava pode ser desligada pela equipe.
    assert claim(client_for(other, ip="198.51.100.4"), site).status_code == 200
    VoteSettings.objects.update(ip_lock=False)
    third = User.objects.create_user(username="third", email="third@pdl.dev", password="Secret123")
    assert claim(client_for(third), site).status_code == 200


@pytest.mark.django_db
def test_l2jbrasil_uses_player_id_instead_of_ip(player, topsite):
    site = make_site(
        name="Top L2JBrasil",
        provider="l2jbrasil",
        vote_url="",
        username="pdlserver",
        _api_key="",
    )
    panel = client_for(player).get("/api/v1/customer/vote/").data
    vote_url = panel["sites"][0]["vote_url"]
    assert vote_url.startswith("https://top.l2jbrasil.com/index.php?a=in&u=pdlserver&player_id=")
    player_id = vote_url.rsplit("=", 1)[1]
    assert len(player_id) == 32 and str(player.id).replace("-", "") not in player_id

    topsite.body = json.dumps({"vote": [{"status": "1", "hours_since_vote": "0", "date": "2026-12-05 10:00:00"}]})
    response = claim(client_for(player), site)
    assert response.status_code == 200, response.data
    assert topsite.calls[0][0] == (
        f"https://top.l2jbrasil.com/votesystem/?hours=12&player_id={player_id}&username=pdlserver&type=json"
    )


@pytest.mark.django_db
def test_hopzone_default_links_confirm_vote_by_ip(player, topsite):
    site = make_site(name="Hopzone.net", provider="hopzone_net", vote_url="", server_id="107905/1")
    panel = client_for(player).get("/api/v1/customer/vote/").data
    assert panel["sites"][0]["vote_url"] == "https://l2.hopzone.net/site/vote/107905/1"

    topsite.body = json.dumps({"voted": True, "voteTime": "2026-12-05 10:00:00", "hopzoneServerTime": "2026-12-05 10:01:00"})
    response = claim(client_for(player, ip="198.51.100.20"), site)
    assert response.status_code == 200, response.data
    assert topsite.calls[0][0] == (
        "https://api.hopzone.net/lineage2/vote?token=secret-token&ip_address=198.51.100.20"
    )


@pytest.mark.django_db
def test_topsite_api_error_is_reported_as_unavailable_not_as_missing_vote(player, topsite):
    site = make_site(name="Hopzone.net", provider="hopzone_net", vote_url="", server_id="107905")
    topsite.body = json.dumps({"status": "error", "error": "Invalid token"})
    response = claim(client_for(player), site)
    assert response.data["error_code"] == "VOTE_CHECK_UNAVAILABLE", response.data


@pytest.mark.django_db
def test_4top_sends_api_key_as_bearer_header_not_in_url(player, topsite):
    site = make_site(name="4TOP", provider="top4teambr", vote_url="", username="l2nightmare", _api_key="tok-4top")
    topsite.body = json.dumps({"voted": 1, "vote_date": "2026-12-05 10:00:00", "votes": 12})
    response = claim(client_for(player, ip="198.51.100.30"), site)
    assert response.status_code == 200, response.data
    assert topsite.calls[0][0] == "https://top.4teambr.com/api.php?name=l2nightmare&ip=198.51.100.30"
    assert topsite.auth == ["Bearer tok-4top"]


@pytest.mark.django_db
def test_ip_providers_send_no_authorization_header(player, topsite):
    site = make_site()
    assert claim(client_for(player), site).status_code == 200
    assert topsite.auth == [None]


@pytest.mark.django_db
def test_hotservers_error_with_has_voted_false_is_unavailable(player, topsite):
    site = make_site(name="HotServers", provider="hotservers", vote_url="", server_id="456")
    topsite.body = json.dumps({"has_voted": False, "vote_time": 0, "response_code": 401, "response_error": "Invalid token"})
    response = claim(client_for(player), site)
    assert response.data["error_code"] == "VOTE_CHECK_UNAVAILABLE", response.data


@pytest.mark.django_db
def test_items_go_to_bag_and_chance_zero_rolls_are_skipped(player, topsite, monkeypatch):
    site = make_site(
        rewards=[
            {"kind": "item", "item_id": 57, "name": "Adena", "quantity": 1000},
            {"kind": "item", "item_id": 4037, "name": "Coin of Luck", "quantity": 1, "chance": 1},
        ]
    )
    monkeypatch.setattr(use_cases.policy, "roll_rewards", lambda rewards, rng=None: [
        {k: v for k, v in r.items() if k != "chance"} for r in rewards if r.get("chance", 100) == 100
    ])
    response = claim(client_for(player), site)
    assert response.status_code == 200, response.data
    assert [r["item_id"] for r in response.data["granted"]] == [57]
    items = BagItem.objects.filter(bag__user=player)
    assert [(item.item_id, item.quantity) for item in items] == [(57, 1000)]


def _seed_character(name="Votante", online=False):
    gateway = DependencyInjection.root().resolve(ILineageGateway)
    assert isinstance(gateway, NullLineageGateway)
    return gateway, gateway.seed_character("voter", name, online=online)


@pytest.mark.django_db
def test_character_delivery_puts_items_in_game_and_rejects_foreign_character(player, topsite):
    VoteSettings.get_solo()
    VoteSettings.objects.update(delivery_mode="character")
    site = make_site(rewards=[{"kind": "item", "item_id": 57, "name": "Adena", "quantity": 500}, {"kind": "tokens", "quantity": 2}])
    api = client_for(player)
    api.post("/api/v1/customer/server/accounts/register/", {"password": "l2pass123"}, format="json")
    gateway, char = _seed_character()

    missing = claim(api, site)
    assert missing.status_code == 400
    assert missing.data["error_code"] == "INVALID_VOTE_CONFIG"

    foreign = claim(api, site, login="someone-else", char_id=char.char_id)
    assert foreign.status_code == 403

    panel = api.get("/api/v1/customer/vote/").data
    assert panel["delivery_mode"] == "character"
    assert panel["characters"][0]["name"] == "Votante"

    response = claim(api, site, login="voter", char_id=char.char_id)
    assert response.status_code == 200, response.data
    assert response.data["delivered_to"] == "Votante"
    adena = [item for item in gateway.list_character_items(char.char_id) if item.item_id == 57]
    assert adena and adena[0].quantity == 500
    assert not BagItem.objects.filter(bag__user=player).exists()
    player.refresh_from_db()
    assert player.fichas == 2


@pytest.mark.django_db
def test_failed_game_delivery_rolls_back_the_claim(player, topsite, monkeypatch):
    VoteSettings.get_solo()
    VoteSettings.objects.update(delivery_mode="character")
    site = make_site(rewards=[{"kind": "item", "item_id": 57, "name": "Adena", "quantity": 500}, {"kind": "tokens", "quantity": 2}])
    api = client_for(player)
    api.post("/api/v1/customer/server/accounts/register/", {"password": "l2pass123"}, format="json")
    gateway, char = _seed_character()

    def boom(*args, **kwargs):
        raise RuntimeError("game db down")

    monkeypatch.setattr(gateway, "deposit_item", boom)
    assert claim(api, site, login="voter", char_id=char.char_id).status_code == 500
    assert VoteClaim.objects.count() == 0
    player.refresh_from_db()
    assert player.fichas == 0


@pytest.mark.django_db
def test_combo_pays_once_when_every_site_is_voted(player, topsite):
    VoteSettings.get_solo()
    VoteSettings.objects.update(combo_enabled=True, combo_rewards=[{"kind": "tokens", "quantity": 50, "chance": 100}])
    first = make_site(name="A", position=1)
    second = make_site(name="B", position=2, provider="hopzone_net")
    api = client_for(player)
    one = claim(api, first)
    assert one.data["combo"] is None
    assert one.data["panel"]["combo"]["progress"] == 1
    two = claim(api, second)
    assert two.status_code == 200, two.data
    assert two.data["combo"] == [{"kind": "tokens", "quantity": 50}]
    assert two.data["panel"]["combo"]["claimed"] is True
    player.refresh_from_db()
    assert player.fichas == 5 + 5 + 50
    assert VoteClaim.objects.filter(kind="combo").count() == 1


@pytest.mark.django_db
def test_disabled_system_and_unknown_site(player, topsite):
    site = make_site()
    api = client_for(player)
    unknown = api.post("/api/v1/customer/vote/12345678-1234-5678-1234-567812345678/claim/", {}, format="json")
    assert unknown.status_code == 404
    VoteSettings.get_solo()
    VoteSettings.objects.update(enabled=False)
    disabled = claim(api, site)
    assert disabled.status_code == 403
    assert disabled.data["error_code"] == "VOTE_DISABLED"


@pytest.mark.django_db
def test_monthly_ranking_counts_votes(player, topsite):
    site = make_site()
    other = User.objects.create_user(username="rival", email="rival@pdl.dev", password="Secret123", display_name="Rival")
    for user, ip in ((player, "203.0.113.1"), (other, "203.0.113.2")):
        assert claim(client_for(user, ip), site).status_code == 200
    second = make_site(name="Second", provider="l2top_co", server_id="1")
    assert claim(client_for(other, "203.0.113.2"), second).status_code == 200
    ranking = client_for(player).get("/api/v1/customer/vote/").data["ranking"]
    assert ranking[0] == {"position": 1, "name": "Rival", "votes": 2}
    assert ranking[1]["name"] == "voter"


@pytest.mark.django_db
def test_retired_topsite_cannot_be_created(staff):
    response = client_for(staff).post(TOPSITES, {"name": "X", "provider": "itopz", "server_id": "1"}, format="json")
    assert response.status_code == 400
    assert response.data["error_code"] == "INVALID_VOTE_CONFIG"


@pytest.mark.django_db
def test_vote_requires_authentication():
    assert APIClient().get("/api/v1/customer/vote/").status_code in (401, 403)


# ----------------------------------------------------------------------------- staff


@pytest.mark.django_db
def test_staff_configures_topsite_without_exposing_api_key(staff, topsite):
    api = client_for(staff)
    created = api.post(
        TOPSITES,
        {
            "name": "Hopzone",
            "provider": "hopzone_net",
            "api_key": "super-secret",
            "vote_url": "https://l2.hopzone.net/lineage2/vote/1",
            "cooldown_hours": 12,
            "rewards": [{"kind": "item", "item_id": 57, "name": "Adena", "quantity": 10, "chance": 40}],
        },
        format="json",
    )
    assert created.status_code == 201, created.data
    assert created.data["has_api_key"] is True
    assert "super-secret" not in json.dumps(created.data)
    row = Topsite.objects.get(id=created.data["id"])
    assert row.api_key_sealed and "super-secret" not in row.api_key_sealed

    edited = api.patch(f"{TOPSITES}{row.id}/", {"cooldown_hours": 24, "api_key": ""}, format="json")
    assert edited.status_code == 200
    assert edited.data["cooldown_hours"] == 24 and edited.data["has_api_key"] is True

    config = api.get("/api/v1/staff/vote/").data
    assert config["topsites"][0]["rewards"][0]["chance"] == 40
    assert {p["code"] for p in config["providers"]} >= {"l2jbrasil", "l2topzone", "hopzone_net", "custom"}
    assert "super-secret" not in json.dumps(config)

    tested = api.post(f"{TOPSITES}{row.id}/test/", {"ip": "198.51.100.9"}, format="json")
    assert tested.status_code == 200, tested.data
    assert tested.data["voted"] is True
    assert tested.data["url"] == "https://api.hopzone.net/lineage2/vote?token=***&ip_address=198.51.100.9"
    assert VoteClaim.objects.count() == 0

    cleared = api.patch(f"{TOPSITES}{row.id}/", {"clear_api_key": True}, format="json")
    assert cleared.data["has_api_key"] is False
    assert "api_key" in cleared.data["missing"]

    assert api.delete(f"{TOPSITES}{row.id}/").status_code == 204
    assert api.delete(f"{TOPSITES}{row.id}/").status_code == 404


@pytest.mark.parametrize(
    "payload",
    [
        {"name": "X", "provider": "nope"},
        {"name": "", "provider": "l2topzone"},
        {"name": "X", "provider": "l2topzone", "cooldown_hours": 0},
        {"name": "X", "provider": "l2topzone", "cooldown_hours": 500},
        {"name": "X", "provider": "l2topzone", "vote_url": "javascript:alert(1)"},
        {"name": "X", "provider": "custom"},
        # Endpoint de total do servidor: sem {ip}/{player_id} nunca confirma um jogador.
        {"name": "X", "provider": "hopzone_net", "check_url": "https://api.hopzone.net/lineage2/votes?token=abc"},
        {"name": "X", "provider": "custom", "check_url": "https://t.example/check?k={api_key}"},
        {"name": "X", "provider": "l2topzone", "rewards": [{"kind": "tokens", "quantity": 1, "chance": 0}]},
        {"name": "X", "provider": "l2topzone", "rewards": [{"kind": "item", "item_id": 0, "quantity": 1}]},
    ],
)
@pytest.mark.django_db
def test_staff_topsite_validation(staff, payload):
    response = client_for(staff).post(TOPSITES, payload, format="json")
    assert response.status_code == 400, response.data
    assert response.data["error_code"] == "INVALID_VOTE_CONFIG"


@pytest.mark.django_db
def test_staff_settings_and_claim_audit(staff, player, topsite):
    api = client_for(staff)
    saved = api.put(
        "/api/v1/staff/vote/",
        {"delivery_mode": "character", "check_timeout": 5, "combo_enabled": True, "combo_rewards": [{"kind": "tokens", "quantity": 3}]},
        format="json",
    )
    assert saved.status_code == 200, saved.data
    assert saved.data["delivery_mode"] == "character" and saved.data["combo_rewards"][0]["chance"] == 100
    for invalid in (
        {"delivery_mode": "mail"},
        {"check_timeout": 99},
        {"combo_enabled": True, "combo_rewards": []},
        {"ranking_size": 1},
    ):
        assert api.put("/api/v1/staff/vote/", invalid, format="json").status_code == 400

    api.put("/api/v1/staff/vote/", {"delivery_mode": "bag", "combo_enabled": False}, format="json")
    site = make_site()
    assert claim(client_for(player), site).status_code == 200
    audit = api.get("/api/v1/staff/vote/claims/?q=voter").data["results"]
    assert audit[0]["username"] == "voter" and audit[0]["ip"] == "203.0.113.7"
    config = api.get("/api/v1/staff/vote/").data
    assert config["totals"] == {"today": 1, "month": 1, "total": 1}
    assert config["topsites"][0]["stats"]["total"] == 1


@pytest.mark.django_db
def test_player_cannot_reach_staff_vote(player):
    api = client_for(player)
    assert api.get("/api/v1/staff/vote/").status_code == 403
    assert api.post(TOPSITES, {"name": "X", "provider": "l2topzone"}, format="json").status_code == 403


@pytest.mark.parametrize(
    ("language", "expected"),
    [
        ("en", "You already claimed this topsite's vote. Wait for the next interval."),
        ("es", "Ya reclamaste el voto de este topsite. Espera el próximo intervalo."),
    ],
)
@pytest.mark.django_db
def test_vote_errors_are_translated(player, topsite, language, expected):
    site = make_site()
    api = client_for(player)
    assert claim(api, site).status_code == 200
    response = api.post(
        f"/api/v1/customer/vote/{site.id}/claim/", {}, format="json", HTTP_ACCEPT_LANGUAGE=language
    )
    assert response.status_code == 409
    assert response.data["message"] == expected


@pytest.mark.django_db
def test_migration_disables_sites_of_retired_topsites():
    import importlib

    from django.apps import apps as django_apps

    retired = make_site(name="Old iTopZ", provider="l2top_co", server_id="1")
    kept = make_site(name="Kept", provider="l2top_co", server_id="2")
    Topsite.objects.filter(id=retired.id).update(provider="itopz")
    module = importlib.import_module("apps.vote.migrations.0002_retire_dead_topsites")
    module.retire(django_apps, None)
    retired.refresh_from_db()
    kept.refresh_from_db()
    assert (retired.provider, retired.enabled) == ("custom", False)
    assert (kept.provider, kept.enabled) == ("l2top_co", True)
