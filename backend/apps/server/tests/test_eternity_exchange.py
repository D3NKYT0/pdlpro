"""Câmbio painel ↔ jogo no dialeto Eternity (fila ``webshop_deliveries``).

SQLite valida o algoritmo e as colunas do schema L2JEternity; trava de linha e metadados
de engine são substituídos pelos equivalentes do SQLite. A homologação ainda exige um teste
real com personagem offline no MySQL do jogo.
"""

import re
import sqlite3

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError
from sqlalchemy import create_engine, text

from apps.server.infrastructure.lineage.catalog import LineageQueryCatalog
from apps.server.infrastructure.sqlalchemy_gateway import SqlAlchemyLineageGateway
from common.architecture.exceptions import ValidationDomainError

DIALECTS_AND_QUEUES = [
    ("eternity", "webshop_deliveries"),
    ("dreamv3", "items_delayed"),
    ("lucerav2", "items_delayed"),
    ("mobius", "items_delayed"),
]


@pytest.fixture
def gateway():
    queries = LineageQueryCatalog.load("eternity")
    queries._statements = dict(queries._statements)
    for name in ("exchange_get_receipt", "exchange_character", "exchange_stacks"):
        queries._statements[name] = re.sub(r"\s+FOR UPDATE\s*$", "", queries[name], flags=re.IGNORECASE)
    queries._statements["exchange_insert_receipt"] = (
        "INSERT INTO pdl_exchange_receipts(receipt,completed) VALUES(:receipt,0) ON CONFLICT(receipt) DO NOTHING"
    )
    queries._statements["deposit_item"] = queries["deposit_item"].replace(
        "ON DUPLICATE KEY UPDATE id = id", "ON CONFLICT(order_id, line_no) DO NOTHING"
    )
    engine = create_engine("sqlite://")
    with engine.begin() as conn:
        for sql in (
            "CREATE TABLE pdl_exchange_receipts(receipt TEXT PRIMARY KEY, completed INTEGER, error TEXT DEFAULT '')",
            "CREATE TABLE characters(charId INTEGER PRIMARY KEY, char_name TEXT, account_name TEXT, online INTEGER)",
            (
                "CREATE TABLE items(object_id INTEGER PRIMARY KEY, owner_id INTEGER, item_id INTEGER, count INTEGER, "
                "enchant_level INTEGER, loc TEXT)"
            ),
            (
                "CREATE TABLE webshop_deliveries(id INTEGER PRIMARY KEY AUTOINCREMENT, order_id TEXT NOT NULL, "
                "line_no INTEGER NOT NULL, char_id INTEGER NOT NULL, item_id INTEGER NOT NULL, "
                "quantity INTEGER NOT NULL, enchant_level INTEGER, augment_option_1 INTEGER, "
                "augment_option_2 INTEGER, element_fire INTEGER, element_water INTEGER, element_wind INTEGER, "
                "element_earth INTEGER, element_holy INTEGER, element_dark INTEGER, UNIQUE(order_id, line_no))"
            ),
            "INSERT INTO characters VALUES(42,'Aster','owner',0)",
            (
                "INSERT INTO items VALUES(10,42,57,5,0,'INVENTORY'),(11,42,57,20,0,'WAREHOUSE'),"
                "(12,42,57,999,0,'AUCTION'),(13,42,57,999,3,'INVENTORY')"
            ),
        ):
            conn.execute(text(sql))
    result = SqlAlchemyLineageGateway(queries)
    result._engine = engine
    result.assert_exchange_ready = lambda: None
    yield result
    engine.dispose()


def _rows(gateway, sql):
    with gateway._engine.connect() as conn:
        return conn.execute(text(sql)).all()


def test_eternity_ships_every_exchange_query():
    queries = LineageQueryCatalog.load("eternity")
    for name in (
        "exchange_table_engines", "exchange_create_receipts", "exchange_insert_receipt", "exchange_get_receipt",
        "exchange_complete_receipt", "exchange_reject_receipt", "exchange_character", "exchange_stacks",
        "exchange_decrement", "exchange_delete_empty",
    ):
        assert queries.has(name), name


def test_deposit_goes_to_the_webshop_queue_once_per_receipt(gateway):
    for _ in range(3):
        gateway.exchange_coins("deposit", "owner", 42, 57, 10, "to_game")
    assert _rows(gateway, "SELECT order_id, line_no, char_id, item_id, quantity, enchant_level FROM webshop_deliveries") == [
        ("pdl:exchange:deposit", 1, 42, 57, 10, 0),
    ]
    assert _rows(gateway, "SELECT completed FROM pdl_exchange_receipts") == [(1,)]
    assert _rows(gateway, "SELECT SUM(count) FROM items WHERE loc IN ('INVENTORY','WAREHOUSE') AND enchant_level=0") == [(25,)]


def test_withdraw_consumes_plain_coins_in_inventory_and_warehouse_once(gateway):
    for _ in range(3):
        gateway.exchange_coins("withdraw", "owner", 42, 57, 10, "from_game")
    assert _rows(gateway, "SELECT object_id, count FROM items ORDER BY object_id") == [
        (11, 15), (12, 999), (13, 999),
    ]


def test_withdraw_of_the_whole_balance_removes_the_empty_stacks(gateway):
    gateway.exchange_coins("all", "owner", 42, 57, 25, "from_game")
    assert _rows(gateway, "SELECT object_id FROM items ORDER BY object_id") == [(12,), (13,)]


@pytest.mark.parametrize("cause", ["balance", "online", "ownership"])
def test_rejections_change_nothing_and_stay_terminal(gateway, cause):
    quantity = 26 if cause == "balance" else 10
    login = "other" if cause == "ownership" else "owner"
    if cause == "online":
        with gateway._engine.begin() as conn:
            conn.execute(text("UPDATE characters SET online=1"))
    with pytest.raises(ValidationDomainError):
        gateway.exchange_coins("rejected", login, 42, 57, quantity, "from_game")
    assert _rows(gateway, "SELECT SUM(count) FROM items") == [(2023,)]
    assert _rows(gateway, "SELECT completed FROM pdl_exchange_receipts") == [(-1,)]
    with gateway._engine.begin() as conn:
        conn.execute(text("UPDATE characters SET online=0"))
    with pytest.raises(ValidationDomainError):
        gateway.exchange_coins("rejected", "owner", 42, 57, 10, "from_game")
    assert _rows(gateway, "SELECT SUM(count) FROM items") == [(2023,)]


@pytest.mark.parametrize("enabled", [False, True])
def test_online_deposit_follows_the_delivery_setting(gateway, settings, enabled):
    settings.LINEAGE_ALLOW_ONLINE_DELIVERY = enabled
    with gateway._engine.begin() as conn:
        conn.execute(text("UPDATE characters SET online=1"))
    if enabled:
        gateway.exchange_coins("online", "owner", 42, 57, 10, "to_game")
    else:
        with pytest.raises(ValidationDomainError):
            gateway.exchange_coins("online", "owner", 42, 57, 10, "to_game")
    assert _rows(gateway, "SELECT COALESCE(SUM(quantity), 0) FROM webshop_deliveries") == [(10 if enabled else 0,)]


def _information_schema(dialect: str, engines: dict[str, str]) -> list[dict]:
    """Roda ``exchange_table_engines`` do dialeto num information_schema simulado."""
    connection = sqlite3.connect(":memory:")
    connection.row_factory = sqlite3.Row
    connection.create_function("DATABASE", 0, lambda: "game")
    connection.execute("ATTACH DATABASE ':memory:' AS information_schema")
    connection.execute("CREATE TABLE information_schema.TABLES (TABLE_SCHEMA TEXT, TABLE_NAME TEXT, ENGINE TEXT)")
    connection.executemany(
        "INSERT INTO information_schema.TABLES VALUES ('game', ?, ?)", list(engines.items())
    )
    connection.execute("INSERT INTO information_schema.TABLES VALUES ('other', 'items', 'InnoDB')")
    rows = [dict(row) for row in connection.execute(LineageQueryCatalog.load(dialect)["exchange_table_engines"])]
    connection.close()
    return rows


def _ready_gateway(dialect: str, engines: dict[str, str]) -> SqlAlchemyLineageGateway:
    rows = _information_schema(dialect, engines)
    gateway = SqlAlchemyLineageGateway(LineageQueryCatalog.load(dialect))
    gateway._fetch = lambda name, *_: rows if name == "exchange_table_engines" else []
    return gateway


@pytest.mark.parametrize("dialect,queue", DIALECTS_AND_QUEUES)
def test_readiness_accepts_innodb_tables_and_the_dialect_queue(dialect, queue):
    tables = {"characters": "InnoDB", "items": "InnoDB", queue: "InnoDB", "pdl_exchange_receipts": "InnoDB"}
    _ready_gateway(dialect, tables).assert_exchange_ready()


@pytest.mark.parametrize("dialect,queue", DIALECTS_AND_QUEUES)
@pytest.mark.parametrize("table", ["characters", "items", "queue", "pdl_exchange_receipts"])
@pytest.mark.parametrize("engine", ["MyISAM", None])
def test_readiness_names_each_missing_or_nontransactional_table(dialect, queue, table, engine):
    name = queue if table == "queue" else table
    tables = {"characters": "InnoDB", "items": "InnoDB", queue: "InnoDB", "pdl_exchange_receipts": "InnoDB"}
    if engine is None:
        del tables[name]
    else:
        tables[name] = engine
    with pytest.raises(RuntimeError, match=rf"{name} \({engine.upper() if engine else 'ausente'}\)"):
        _ready_gateway(dialect, tables).assert_exchange_ready()


def test_readiness_keeps_the_core_tables_when_an_overlay_omits_them():
    gateway = SqlAlchemyLineageGateway(LineageQueryCatalog.load("eternity"))
    gateway._fetch = lambda *_: [{"table_name": "webshop_deliveries", "engine": "InnoDB"}]
    with pytest.raises(RuntimeError, match="characters \\(ausente\\)"):
        gateway.assert_exchange_ready()


class _PreparingGateway:
    def __init__(self, error=None):
        self.error, self.executed = error, []

    def ensure_columns(self):
        return []

    def _execute(self, name, params=None):
        self.executed.append(name)
        return 0

    def assert_exchange_ready(self):
        if self.error:
            raise self.error


def _run_prepare(monkeypatch, settings, gateway):
    from common.di.bootstrap import DependencyInjection

    settings.LINEAGE_DB_ENABLED = True
    monkeypatch.setattr(DependencyInjection, "root", classmethod(lambda cls: type("C", (), {"resolve": lambda self, _: gateway})()))
    call_command("prepare_game_exchange")


def test_prepare_game_exchange_reports_the_tables_to_convert(monkeypatch, settings):
    gateway = _PreparingGateway(RuntimeError("Verifique: characters (MYISAM), items (MYISAM)"))
    with pytest.raises(CommandError, match=r"characters \(MYISAM\), items \(MYISAM\)"):
        _run_prepare(monkeypatch, settings, gateway)
    assert gateway.executed == ["exchange_create_receipts"]


def test_prepare_game_exchange_creates_the_receipts(monkeypatch, settings, capsys):
    gateway = _PreparingGateway()
    _run_prepare(monkeypatch, settings, gateway)
    assert gateway.executed == ["exchange_create_receipts"]
    assert "pdl_exchange_receipts preparada" in capsys.readouterr().out
