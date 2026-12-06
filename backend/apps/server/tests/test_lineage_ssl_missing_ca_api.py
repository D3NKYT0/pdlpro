"""Vínculo de conta com o PEM do TLS ausente: erro 503 explícito, não 500 genérico."""

from __future__ import annotations

import pytest
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient

from apps.server.domain.gateways import ILineageGateway
from apps.server.infrastructure.lineage.catalog import LineageQueryCatalog
from apps.server.infrastructure.sqlalchemy_gateway import SqlAlchemyLineageGateway
from common.di.bootstrap import DependencyInjection

User = get_user_model()


@pytest.fixture
def missing_ca(settings, tmp_path):
    settings.LINEAGE_DB_SSL = True
    settings.LINEAGE_DB_SSL_VERIFY = True
    settings.LINEAGE_DB_SSL_CA = str(tmp_path / "lineage-mysql" / "ca.pem")
    settings.LINEAGE_DB_SSL_CERT = ""
    settings.LINEAGE_DB_SSL_KEY = ""
    return settings.LINEAGE_DB_SSL_CA


def test_gateway_refuses_to_build_engine_without_ca(missing_ca):
    from apps.server.domain.exceptions import LineageSslFileMissingError

    gateway = SqlAlchemyLineageGateway(LineageQueryCatalog.load("eternity"))
    with pytest.raises(LineageSslFileMissingError):
        gateway.validate_credentials("knight", "GamePass1")
    # Sem engine em cache: quando o PEM aparecer, a próxima chamada tenta de novo.
    assert gateway._engine is None


@pytest.mark.django_db
def test_link_account_returns_503_with_specific_code_when_ca_is_missing(missing_ca, monkeypatch):
    player = User.objects.create_user(username="player1", email="p1@pdl.dev", password="Secret123")
    root_gateway = DependencyInjection.root().resolve(ILineageGateway)
    real = SqlAlchemyLineageGateway(LineageQueryCatalog.load("eternity"))
    monkeypatch.setattr(root_gateway, "validate_credentials", real.validate_credentials)

    api = APIClient()
    api.force_authenticate(user=player)
    response = api.post(
        "/api/v1/customer/server/accounts/link/",
        {"login": "knight", "password": "GamePass1"},
        format="json",
        HTTP_ACCEPT_LANGUAGE="en",
    )

    assert response.status_code == 503
    body = response.json()
    assert body["error_code"] == "LINEAGE_SSL_FILE_MISSING", body
    assert body["message"] == "The Lineage database TLS certificate was not found on the panel server."
    assert missing_ca not in str(body)
