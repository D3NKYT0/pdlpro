"""Leitura das respostas dos topsites e regras puras do vote (sem Django nem rede)."""

import json
import random
from datetime import UTC, datetime, timedelta

import pytest

from apps.vote.domain import policy
from apps.vote.domain.topsites import (
    PROVIDERS,
    match_pattern,
    missing_fields,
    parse_generic,
    parse_l2jbrasil,
    render_url,
)


def l2jbrasil_body(status="1", hours=3):
    return json.dumps({"vote": [{"status": "0", "hours_since_vote": "30"}, {"status": status, "hours_since_vote": str(hours), "date": "2026-12-05 10:00:00"}]})


@pytest.mark.parametrize(
    ("body", "expected"),
    [
        (l2jbrasil_body(), True),
        (l2jbrasil_body(hours=13), False),
        (l2jbrasil_body(status="0"), False),
        (json.dumps({"server": "pdl"}), False),
        (json.dumps({"vote": []}), False),
    ],
)
def test_l2jbrasil_reads_last_vote_status_and_hours(body, expected):
    assert parse_l2jbrasil(body, 12).voted is expected


def test_l2jbrasil_invalid_json_falls_back_to_generic_reader():
    assert parse_l2jbrasil("", 12).voted is None
    assert parse_l2jbrasil("TRUE", 12).voted is True


@pytest.mark.parametrize(
    ("body", "expected"),
    [
        ('{"ok": true, "result": {"isVoted": true, "voteTime": 1733400000}}', True),
        ('{"ok": true, "result": {"isVoted": false}}', False),
        ('{"voted": 1, "voteTime": "2026-12-05 10:00:00"}', True),
        ('{"has_voted": "false"}', False),
        ('{"status": "completed"}', True),
        ("TRUE", True),
        ("1", True),
        ("0", False),
        ("FALSE", False),
        ('{"error": "invalid token"}', None),
        ('{"status": "error", "error": "Invalid token"}', None),
        ('{"status": "error"}', None),
        ('{"has_voted": true, "vote_time": 1733400000, "response_code": 200, "response_error": "false"}', True),
        ('{"has_voted": false, "vote_time": 0, "response_code": 200, "response_error": false}', False),
        ('{"has_voted": false, "response_code": 401, "response_error": "Invalid token"}', None),
        ('{"voted": 1, "vote_date": "2026-12-05 10:00:00", "votes": 3}', True),
        ('{"voted": 0, "vote_date": null}', False),
        ('{"error": "Invalid or missing API key"}', None),
        ('{"message": "Invalid apiKey. Server not found."}', False),
        ('{"voted": true, "voteTime": "2026-12-05 10:00:00", "hopzoneServerTime": "2026-12-05 10:01:00"}', True),
        ('{"voted": false, "voteTime": null, "hopzoneServerTime": "2026-12-05 10:01:00"}', False),
        ("<html>blocked</html>", None),
        ("", None),
    ],
)
def test_generic_reader_understands_topsite_formats(body, expected):
    assert parse_generic(body).voted is expected


def test_success_pattern_accepts_json_path_and_regex():
    body = '{"data": [{"vote": {"ok": "yes"}}]}'
    assert match_pattern(body, "json:data.0.vote.ok=yes").voted is True
    assert match_pattern(body, "json:data.0.vote.ok=no").voted is False
    assert match_pattern(body, "json:data.5.vote").voted is False
    assert match_pattern("not json", "json:a").voted is None
    assert match_pattern("Status: VOTED", r"status:\s*voted").voted is True
    assert match_pattern("x", "(").voted is None


def test_provider_parse_prefers_staff_pattern():
    provider = PROVIDERS["l2topzone"]
    assert provider.parse('{"isVoted": false, "custom": "ok"}', 12, '"custom": "ok"').voted is True
    assert provider.parse('{"isVoted": true}', 12).voted is True


def test_render_url_encodes_values_and_keeps_unknown_text():
    url = render_url(
        "https://t.example/check?k={api_key}&ip={ip}&p={player_id}&h={hours}&x={other}",
        {"api_key": "a b&c", "ip": "10.0.0.1", "player_id": "abc", "hours": 12},
    )
    assert url == "https://t.example/check?k=a%20b%26c&ip=10.0.0.1&p=abc&h=12&x={other}"


def test_missing_fields_lists_required_credentials():
    assert missing_fields(PROVIDERS["hotservers"], {"api_key": "x"}) == ["server_id"]
    assert missing_fields(PROVIDERS["l2jbrasil"], {"username": "pdl"}) == []


def test_l2jbrasil_votes_by_player_id_with_official_urls():
    provider = PROVIDERS["l2jbrasil"]
    assert provider.identity == "player_id"
    assert "player_id={player_id}" in provider.vote_url
    assert provider.check_url.startswith("https://top.l2jbrasil.com/votesystem/")


def test_cooldown_and_next_vote():
    now = datetime(2026, 12, 5, 12, tzinfo=UTC)
    assert policy.next_vote_at(None, 12) is None
    assert policy.is_on_cooldown(now - timedelta(hours=11, minutes=59), 12, now) is True
    assert policy.is_on_cooldown(now - timedelta(hours=12), 12, now) is False
    assert policy.month_start(now) == datetime(2026, 12, 1, tzinfo=UTC)


def test_roll_rewards_respects_chance_and_strips_it():
    rewards = [
        {"kind": "tokens", "quantity": 1, "chance": 100},
        {"kind": "tokens", "quantity": 2, "chance": 1},
    ]

    class Low(random.Random):
        def randint(self, a, b):
            return 1

    class High(random.Random):
        def randint(self, a, b):
            return 100

    assert policy.roll_rewards(rewards, Low()) == [{"kind": "tokens", "quantity": 1}, {"kind": "tokens", "quantity": 2}]
    assert policy.roll_rewards(rewards, High()) == [{"kind": "tokens", "quantity": 1}]


def test_combo_needs_every_active_site():
    assert policy.combo_completed(["a", "b"], ["a", "b", "c"]) is True
    assert policy.combo_completed(["a", "b"], ["a"]) is False
    assert policy.combo_completed([], ["a"]) is False


@pytest.mark.parametrize(
    "server_id",
    ["107905", "107905/1", " 107905/1 ", "https://l2.hopzone.net/site/vote/107905/1"],
)
def test_hopzone_net_vote_link_uses_current_site_path(server_id):
    provider = PROVIDERS["hopzone_net"]
    url = render_url(provider.vote_url, {"server_id": provider.clean_server_id(server_id)})
    assert url == "https://l2.hopzone.net/site/vote/107905/1"


def test_hopzone_net_checks_the_individual_vote_endpoint():
    provider = PROVIDERS["hopzone_net"]
    assert provider.check_url == "https://api.hopzone.net/lineage2/vote?token={api_key}&ip_address={ip}"
    assert provider.parse('{"status": "error", "error": "Invalid token"}', 12).voted is None


def test_other_providers_keep_server_id_untouched():
    assert PROVIDERS["hotservers"].clean_server_id(" abc/1 ") == "abc/1"


@pytest.mark.parametrize(
    ("code", "server_id", "expected"),
    [
        # Formatos conferidos nos sites em 2026-12 (o antigo de cada um dava 404).
        ("l2votes", "911", "https://www.l2votes.com/vote/911"),
        ("hotservers", "456", "https://hotservers.org/l2-servers/server-456/vote"),
        ("l2rankzone", "48", "https://l2rankzone.com/lineage2-servers/server/48/vote"),
        ("l2topzone", "18610", "https://l2topzone.com/vote/id/18610"),
        ("l2top_co", "12266", "https://l2top.co/vote/server/12266"),
    ],
)
def test_vote_links_follow_current_topsite_paths(code, server_id, expected):
    provider = PROVIDERS[code]
    assert render_url(provider.vote_url, {"server_id": provider.clean_server_id(server_id)}) == expected


def test_4top_uses_authenticated_api():
    provider = PROVIDERS["top4teambr"]
    assert provider.check_url == "https://top.4teambr.com/api.php?name={username}&ip={ip}"
    assert provider.auth_header == "Bearer {api_key}"
    assert missing_fields(provider, {"username": "x"}) == ["api_key"]


@pytest.mark.parametrize("code", ["hopzone_eu", "itopz", "l2topgameserver"])
def test_dead_topsites_are_out_of_the_catalog(code):
    assert code not in PROVIDERS
