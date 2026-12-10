import pytest
from rest_framework.test import APIClient

from apps.server.application.use_cases import (
    RANKING_LIMIT_DEFAULT,
    RANKING_LIMIT_MAX,
    GetRankingInput,
    GetRankingUseCase,
    clamp_ranking_limit,
    parse_ranking_limit,
)
from apps.server.domain.gateways import ILineageGateway
from apps.server.infrastructure.null_gateway import NullLineageGateway
from common.architecture.exceptions import ValidationDomainError
from common.di.bootstrap import DependencyInjection


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        (None, RANKING_LIMIT_DEFAULT),
        ("", RANKING_LIMIT_DEFAULT),
        ("0", 1),
        ("-3", 1),
        ("999", RANKING_LIMIT_MAX),
        ("7", 7),
    ],
)
def test_parse_ranking_limit_rejects_garbage_and_clamps(raw, expected):
    assert parse_ranking_limit(raw) == expected
    assert clamp_ranking_limit(999) == RANKING_LIMIT_MAX


@pytest.mark.django_db
@pytest.mark.parametrize("raw", ["abc", "10.5", "1'"])
def test_parse_ranking_limit_rejects_non_integer_text(raw):
    with pytest.raises(ValidationDomainError):
        parse_ranking_limit(raw)


@pytest.mark.django_db
@pytest.mark.parametrize("raw", ["abc", "1%27", "10.5"])
def test_public_ranking_invalid_limit_returns_400(raw):
    response = APIClient().get(f"/api/v1/public/server/rankings/pvp/?limit={raw}")
    assert response.status_code == 400


@pytest.mark.django_db
def test_public_ranking_unknown_kind_does_not_echo_input():
    response = APIClient().get("/api/v1/public/server/rankings/%3Cb%3Emarcador/")
    assert response.status_code == 400
    assert "marcador" not in response.content.decode()


@pytest.mark.django_db
@pytest.mark.parametrize("raw", ["abc", "-5"])
def test_public_character_search_invalid_limit_never_500(raw, monkeypatch):
    from apps.server.domain.gateways import ILineageGateway as Gateway

    gateway = DependencyInjection.root().resolve(Gateway)
    seen: list[dict] = []
    monkeypatch.setattr(gateway, "query", lambda name, params: seen.append(params) or [])
    response = APIClient().get(f"/api/v1/public/server/world/search_characters/?query=her&limit={raw}")
    if raw == "abc":
        assert response.status_code == 400
        assert seen == []
    else:
        assert response.status_code == 200
        assert seen[0]["limit"] == 1


@pytest.mark.django_db
def test_public_ranking_forwards_clamped_limit(monkeypatch):
    gateway = DependencyInjection.root().resolve(ILineageGateway)
    seen: list[int] = []

    def capture(limit=10):
        seen.append(limit)
        return []

    monkeypatch.setattr(gateway, "get_top_pvp", capture)
    api = APIClient()
    assert api.get("/api/v1/public/server/rankings/pvp/?limit=999").status_code == 200
    assert api.get("/api/v1/public/server/rankings/pvp/").status_code == 200
    assert api.get("/api/v1/public/server/rankings/pvp/?limit=-8").status_code == 200
    assert seen == [RANKING_LIMIT_MAX, RANKING_LIMIT_DEFAULT, 1]


def test_use_case_clamps_limit_before_gateway(monkeypatch):
    gateway = NullLineageGateway()
    seen: list[int] = []

    def capture(limit=10):
        seen.append(limit)
        return []

    monkeypatch.setattr(gateway, "get_top_pvp", capture)
    GetRankingUseCase(gateway).execute(GetRankingInput(kind="pvp", limit=400))
    assert seen == [RANKING_LIMIT_MAX]
