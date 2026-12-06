"""O probe do Lineage não pode dizer que as colunas de accounts estão prontas quando o ALTER foi negado."""

from unittest.mock import MagicMock, patch

import pytest

from apps.server.domain.exceptions import AccountColumnsPermissionError
from apps.staff.infrastructure.integrations import DjangoIntegrationProbe


def _probe(settings, gateway):
    settings.LINEAGE_DB_ENABLED = True
    settings.GAME_SERVER_IP = ""
    engine = MagicMock()
    with (
        patch("sqlalchemy.create_engine", return_value=engine),
        patch("common.di.bootstrap.DependencyInjection.root") as root,
    ):
        root.return_value.resolve.return_value = gateway
        return DjangoIntegrationProbe(MagicMock(), MagicMock()).test_lineage()


@pytest.mark.parametrize(
    "outcome,ensured,added,error",
    [
        (["linked_uuid"], True, ["linked_uuid"], None),
        (AccountColumnsPermissionError(details={"alter_sql": []}), False, None, "AccountColumnsPermissionError"),
    ],
)
def test_probe_reports_account_columns_in_strict_mode(settings, outcome, ensured, added, error):
    gateway = MagicMock()
    gateway.ensure_columns.side_effect = outcome if isinstance(outcome, Exception) else None
    gateway.ensure_columns.return_value = outcome
    result = _probe(settings, gateway)
    gateway.ensure_columns.assert_called_once_with(strict=True)
    assert result.details["db_ok"] is True
    assert result.details["columns_ensured"] is ensured
    assert result.details.get("columns_added") == added
    assert result.details.get("columns_error") == error
