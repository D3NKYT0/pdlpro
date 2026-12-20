"""Banco do jogo ativado só pelo painel de Integrações, sem LINEAGE_DB_ENABLED no .env."""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from apps.server.domain.gateways import ILineageGateway
from apps.server.infrastructure.lineage.catalog import LineageQueryCatalog
from apps.server.infrastructure.null_gateway import NullLineageGateway
from apps.server.infrastructure.sqlalchemy_gateway import SqlAlchemyLineageGateway
from apps.staff.domain.integrations import SECTION_LINEAGE
from apps.staff.infrastructure.integrations import (
    DjangoIntegrationConfigStore,
    DjangoRuntimeSettingsApplier,
)
from common.di.bootstrap import DependencyInjection

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def _env_with_lineage_off(settings):
    import apps.staff.infrastructure.integrations as mod

    settings.LINEAGE_DB_ENABLED = False
    settings.LINEAGE_QUERY_MODULE = "lucerav2"
    mod._local_rev = 0
    mod._boot_defaults = None
    mod._process_bootstrapped = False
    DependencyInjection.build()
    yield
    mod._local_rev = 0
    mod._boot_defaults = None
    mod._process_bootstrapped = False


@pytest.fixture(autouse=True)
def _rebuild_root_after(settings):
    yield
    # O fixture settings já restaurou LINEAGE_*; volta o container para o gateway nulo.
    DependencyInjection.build()


def _gateway():
    return DependencyInjection.root().resolve(ILineageGateway)


def _save_lineage(**values):
    DjangoIntegrationConfigStore().save_section(SECTION_LINEAGE, values)


def test_panel_enables_game_database_without_env(settings):
    assert isinstance(_gateway(), NullLineageGateway)

    _save_lineage(LINEAGE_DB_ENABLED=True, LINEAGE_QUERY_MODULE="lucerav2")
    DjangoRuntimeSettingsApplier().apply_section(SECTION_LINEAGE)

    assert settings.LINEAGE_DB_ENABLED is True
    assert isinstance(_gateway(), SqlAlchemyLineageGateway)


def test_panel_query_module_change_reloads_catalog(settings):
    _save_lineage(LINEAGE_DB_ENABLED=True, LINEAGE_QUERY_MODULE="lucerav2")
    DjangoRuntimeSettingsApplier().apply_section(SECTION_LINEAGE)
    first = DependencyInjection.root().resolve(LineageQueryCatalog)

    _save_lineage(LINEAGE_DB_ENABLED=True, LINEAGE_QUERY_MODULE="eternity")
    DjangoRuntimeSettingsApplier().apply_section(SECTION_LINEAGE)
    second = DependencyInjection.root().resolve(LineageQueryCatalog)

    assert second is not first
    assert settings.LINEAGE_QUERY_MODULE == "eternity"


def test_panel_disabling_returns_to_null_gateway(settings):
    _save_lineage(LINEAGE_DB_ENABLED=True)
    DjangoRuntimeSettingsApplier().apply_section(SECTION_LINEAGE)
    assert isinstance(_gateway(), SqlAlchemyLineageGateway)

    _save_lineage(LINEAGE_DB_ENABLED=False)
    DjangoRuntimeSettingsApplier().apply_section(SECTION_LINEAGE)
    assert isinstance(_gateway(), NullLineageGateway)


def test_same_mode_keeps_gateway_and_only_resets_pool(settings):
    _save_lineage(LINEAGE_DB_ENABLED=True, LINEAGE_DB_HOST="10.0.0.1")
    DjangoRuntimeSettingsApplier().apply_section(SECTION_LINEAGE)
    gateway = _gateway()

    _save_lineage(LINEAGE_DB_ENABLED=True, LINEAGE_DB_HOST="10.0.0.2")
    DjangoRuntimeSettingsApplier().apply_section(SECTION_LINEAGE)

    assert _gateway() is gateway
    assert settings.LINEAGE_DB_HOST == "10.0.0.2"


def test_first_api_request_after_boot_uses_panel_gateway(settings):
    from common.middleware import IntegrationOverlayMiddleware

    _save_lineage(LINEAGE_DB_ENABLED=True)
    seen = {}

    def view(request):
        seen["gateway"] = request.container.resolve(ILineageGateway)
        return "ok"

    request = SimpleNamespace(
        path_info="/api/v1/server/status/",
        container=DependencyInjection.root().create_scope(),
    )
    IntegrationOverlayMiddleware(view)(request)

    assert isinstance(seen["gateway"], SqlAlchemyLineageGateway)


def test_celery_task_applies_panel_settings(settings):
    from core.celery import apply_integration_overlay

    _save_lineage(LINEAGE_DB_ENABLED=True, LINEAGE_QUERY_MODULE="lucerav2")
    apply_integration_overlay()

    assert settings.LINEAGE_DB_ENABLED is True
    assert isinstance(_gateway(), SqlAlchemyLineageGateway)


def test_prepare_command_reads_panel_settings(settings, monkeypatch):
    from django.core.management import call_command

    _save_lineage(LINEAGE_DB_ENABLED=True)
    monkeypatch.setattr(SqlAlchemyLineageGateway, "ensure_columns", lambda self, strict=False: [])

    call_command("prepare_lineage_database")

    assert settings.LINEAGE_DB_ENABLED is True
