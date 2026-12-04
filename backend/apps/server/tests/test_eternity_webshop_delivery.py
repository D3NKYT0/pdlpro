"""Entrega do painel ao jogo no Eternity: fila ``webshop_deliveries`` ou gravação em ``items``.

Online vai pela fila. Offline grava em ``items`` com IDs do intervalo reservado, ou pela fila
quando o intervalo não está configurado ou não comporta a entrega. O SQLite valida o algoritmo e o SQL (sem ``FOR UPDATE`` e com o equivalente de
``ON DUPLICATE KEY``). A homologação ainda exige uma entrega real no gameserver.
"""

import re
from uuid import uuid4

import pytest
from sqlalchemy import create_engine
from sqlalchemy.exc import IntegrityError

from apps.server.domain.exceptions import (
    CharacterOfflineRequiredError,
    CharacterServiceUnavailableError,
    GameAccountNotFoundError,
)
from apps.server.infrastructure.lineage.catalog import LineageQueryCatalog
from apps.server.infrastructure.sqlalchemy_gateway import (
    MAX_UNSTACKED_UNITS,
    SqlAlchemyLineageGateway,
)
from common.architecture.exceptions import ValidationDomainError

# A classificação do item consulta o catálogo customizado do painel.
pytestmark = pytest.mark.django_db

FIRST, LAST = 400000000, 400000200
ADENA, SWORD, SCROLL, RARE, BROKEN = 57, 1, 955, 1538, 99999


@pytest.fixture
def gateway(settings):
    settings.LINEAGE_QUERY_MODULE = "eternity"
    settings.LINEAGE_ALLOW_ONLINE_DELIVERY = False
    settings.LINEAGE_CREATION_ID_MIN = 0
    settings.LINEAGE_CREATION_ID_MAX = 0
    catalog = LineageQueryCatalog.load("eternity")
    for name in ("delivery_character", "deposit_stack"):
        catalog._statements[name] = re.sub(r"\s+FOR UPDATE[\s\S]*$", "", catalog[name])
    catalog._statements["creation_lock"] = "SELECT 1"
    catalog._statements["creation_unlock"] = "SELECT 1"
    catalog._statements["creation_storage"] = (
        "SELECT 'characters' AS table_name, 'InnoDB' AS engine UNION ALL SELECT 'items', 'InnoDB'"
    )
    assert "ON DUPLICATE KEY UPDATE id = id" in catalog["deposit_item"]
    catalog._statements["deposit_item"] = catalog["deposit_item"].replace(
        "ON DUPLICATE KEY UPDATE id = id", "ON CONFLICT (order_id, line_no) DO NOTHING"
    )
    catalog._statements["deposit_storage"] = (
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name='webshop_deliveries'"
    )
    engine = create_engine("sqlite://")
    with engine.begin() as connection:
        connection.exec_driver_sql(
            "CREATE TABLE characters (charId INTEGER PRIMARY KEY, char_name TEXT, online INTEGER)"
        )
        connection.exec_driver_sql(
            "CREATE TABLE items (owner_id INTEGER, object_id INTEGER PRIMARY KEY, "
            f"item_id INTEGER CHECK(item_id != {BROKEN} OR object_id < {FIRST + 1}), "
            "count INTEGER, enchant_level INTEGER, loc TEXT, loc_data INTEGER, "
            "mana_left INTEGER DEFAULT -1, time INTEGER DEFAULT 0, agathion_energy INTEGER DEFAULT -1, "
            "is_event INTEGER DEFAULT 0)"
        )
        connection.exec_driver_sql("CREATE TABLE item_attributes (itemId INTEGER PRIMARY KEY, augAttributes INTEGER)")
        connection.exec_driver_sql("CREATE TABLE item_elementals (itemId INTEGER, elemType INTEGER, elemValue INTEGER, PRIMARY KEY (itemId, elemType))")
        for table, column in (("item_special_abilities", "objectId"), ("pets", "item_obj_id")):
            connection.exec_driver_sql(f"CREATE TABLE {table} ({column} INTEGER)")
        connection.exec_driver_sql(
            "CREATE TABLE webshop_deliveries (id INTEGER PRIMARY KEY, order_id TEXT NOT NULL, "
            "line_no INTEGER NOT NULL DEFAULT 1, char_id INTEGER NOT NULL, item_id INTEGER NOT NULL CHECK(item_id > 0), "
            "quantity INTEGER NOT NULL CHECK(quantity > 0), enchant_level INTEGER NOT NULL DEFAULT 0, "
            "augment_option_1 INTEGER NOT NULL DEFAULT 0, augment_option_2 INTEGER NOT NULL DEFAULT 0, "
            "element_fire INTEGER NOT NULL DEFAULT 0, element_water INTEGER NOT NULL DEFAULT 0, "
            "element_wind INTEGER NOT NULL DEFAULT 0, element_earth INTEGER NOT NULL DEFAULT 0, "
            "element_holy INTEGER NOT NULL DEFAULT 0, element_dark INTEGER NOT NULL DEFAULT 0, "
            "status TEXT NOT NULL DEFAULT 'PENDING', delivered_quantity INTEGER NOT NULL DEFAULT 0, "
            "UNIQUE (order_id, line_no))"
        )
        # O banco de homologação tem personagem com online = 2, além de 0 e 1.
        connection.exec_driver_sql(
            "INSERT INTO characters VALUES (42, 'Aster', 0), (44, 'Castor', 1), (45, 'Trader', 2)"
        )
    gateway = SqlAlchemyLineageGateway(catalog)
    gateway._engine = engine
    yield gateway
    engine.dispose()


def queue(gateway):
    with gateway._engine.connect() as connection:
        return [tuple(row) for row in connection.exec_driver_sql(
            "SELECT order_id, line_no, char_id, item_id, quantity, enchant_level, status, delivered_quantity "
            "FROM webshop_deliveries ORDER BY id"
        )]


def test_offline_deposit_without_the_reserved_range_queues_one_pending_line(gateway):
    delivery = str(uuid4())
    gateway.deposit_item("Aster", 1, 3, 10, delivery)
    assert queue(gateway) == [(f"pdl:{delivery}", 1, 42, 1, 3, 10, "PENDING", 0)]
    with gateway._engine.connect() as connection:
        assert connection.exec_driver_sql("SELECT COUNT(*) FROM items").scalar() == 0


@pytest.mark.parametrize("name,char_id", [("Castor", 44), ("Trader", 45)])
def test_online_deposit_queues_only_when_online_delivery_is_enabled(gateway, settings, name, char_id):
    with pytest.raises(CharacterOfflineRequiredError):
        gateway.deposit_item(name, 1, 1, 10)
    assert queue(gateway) == []

    settings.LINEAGE_ALLOW_ONLINE_DELIVERY = True
    assert gateway.allows_online_delivery()
    gateway.deposit_item(name, 1, 1, 10)
    assert [row[2:7] for row in queue(gateway)] == [(char_id, 1, 1, 10, "PENDING")]


def test_repeating_the_same_delivery_does_not_duplicate_or_reset_the_line(gateway):
    gateway.deposit_item("Aster", 57, 500, 0, "same")
    with gateway._engine.begin() as connection:
        connection.exec_driver_sql("UPDATE webshop_deliveries SET status='DELIVERED', delivered_quantity=500")
    gateway.deposit_item("Aster", 57, 500, 0, "same")
    assert queue(gateway) == [("pdl:same", 1, 42, 57, 500, 0, "DELIVERED", 500)]


def test_deliveries_without_an_identifier_are_distinct(gateway):
    gateway.deposit_item("Aster", 57, 1, 0)
    gateway.deposit_item("Aster", 57, 1, 0)
    orders = {row[0] for row in queue(gateway)}
    assert len(orders) == 2
    assert all(order.startswith("pdl:") and len(order) <= 128 for order in orders)


def test_missing_queue_table_is_unavailable(gateway):
    with gateway._engine.begin() as connection:
        connection.exec_driver_sql("DROP TABLE webshop_deliveries")
    with pytest.raises(CharacterServiceUnavailableError):
        gateway.deposit_item("Aster", 1, 1, 0)


def test_online_without_the_queue_table_must_go_offline(gateway, settings):
    settings.LINEAGE_ALLOW_ONLINE_DELIVERY = True
    with gateway._engine.begin() as connection:
        connection.exec_driver_sql("DROP TABLE webshop_deliveries")
    with pytest.raises(CharacterOfflineRequiredError):
        gateway.deposit_item("Castor", 1, 1, 0)


def test_missing_query_is_unavailable_before_connecting(gateway, monkeypatch):
    gateway._sql._statements.pop("deposit_item")
    monkeypatch.setattr(gateway, "_engine_or_create", lambda: pytest.fail("Não deve abrir conexão."))
    with pytest.raises(CharacterServiceUnavailableError):
        gateway.deposit_item("Aster", 1, 1, 0)


@pytest.mark.parametrize("quantity,enchant", [(0, 0), (-1, 0), (1, -1)])
def test_rejects_invalid_quantity_and_enchant(gateway, quantity, enchant):
    with pytest.raises(ValidationDomainError):
        gateway.deposit_item("Aster", 1, quantity, enchant)
    assert queue(gateway) == []


def test_unknown_character_is_rejected(gateway):
    with pytest.raises(GameAccountNotFoundError):
        gateway.deposit_item("Missing", 1, 1, 0)
    assert queue(gateway) == []


def test_queue_failure_is_reported_and_writes_nothing(gateway):
    with pytest.raises(IntegrityError):
        gateway.deposit_item("Aster", 0, 1, 0)
    assert queue(gateway) == []


@pytest.fixture
def ranged(gateway, settings):
    settings.LINEAGE_CREATION_ID_MIN = FIRST
    settings.LINEAGE_CREATION_ID_MAX = LAST
    return gateway


def add_item(gateway, object_id, owner, item, count, enchant=0, loc="INVENTORY", **extra):
    row = {"object_id": object_id, "owner_id": owner, "item_id": item, "count": count,
           "enchant_level": enchant, "loc": loc, "loc_data": 0, "time": -1, **extra}
    with gateway._engine.begin() as connection:
        connection.exec_driver_sql(
            f"INSERT INTO items ({', '.join(row)}) VALUES ({', '.join('?' * len(row))})", tuple(row.values())
        )


def items(gateway):
    with gateway._engine.connect() as connection:
        return [tuple(row) for row in connection.exec_driver_sql(
            "SELECT object_id, owner_id, item_id, count, enchant_level, loc FROM items ORDER BY object_id"
        )]


def test_offline_with_the_range_writes_into_items_and_skips_the_queue(ranged):
    ranged.deposit_item("Aster", SWORD, 1, 10)
    assert items(ranged) == [(FIRST, 42, SWORD, 1, 10, "INVENTORY")]
    assert queue(ranged) == []
    with ranged._engine.connect() as connection:
        assert connection.exec_driver_sql(
            "SELECT loc_data, mana_left, time, agathion_energy FROM items"
        ).one() == (0, -1, -1, -1)


def test_offline_with_the_range_does_not_need_the_queue_table(ranged):
    with ranged._engine.begin() as connection:
        connection.exec_driver_sql("DROP TABLE webshop_deliveries")
    ranged.deposit_item("Aster", SWORD, 1, 0)
    assert len(items(ranged)) == 1


@pytest.mark.parametrize("name", ["Castor", "Trader"])
def test_online_with_the_range_uses_only_the_queue(ranged, settings, name):
    with pytest.raises(CharacterOfflineRequiredError):
        ranged.deposit_item(name, SWORD, 1, 10)
    assert queue(ranged) == [] and items(ranged) == []
    settings.LINEAGE_ALLOW_ONLINE_DELIVERY = True
    ranged.deposit_item(name, SWORD, 1, 10)
    assert len(queue(ranged)) == 1 and items(ranged) == []


def test_offline_increments_the_existing_inventory_stack(ranged):
    add_item(ranged, 10, 42, ADENA, 150)
    add_item(ranged, 11, 42, ADENA, 50, loc="WAREHOUSE")
    add_item(ranged, 12, 44, ADENA, 500)
    ranged.deposit_item("Aster", ADENA, 1000, 0)
    assert [(row[0], row[3]) for row in items(ranged)] == [(10, 1150), (11, 50), (12, 500)]


def test_offline_creates_one_stack_when_stacking_is_proven(ranged):
    add_item(ranged, 12, 44, SCROLL, 30)
    ranged.deposit_item("Aster", SCROLL, 500, 0)
    assert items(ranged)[1:] == [(FIRST, 42, SCROLL, 500, 0, "INVENTORY")]


@pytest.mark.parametrize("extra", [{"time": 1788368559390}, {"is_event": 1}, {"mana_left": 20}])
def test_offline_does_not_add_to_a_temporary_stack(ranged, extra):
    add_item(ranged, 10, 42, SCROLL, 5, **extra)
    ranged.deposit_item("Aster", SCROLL, 3, 0)
    assert [(row[0], row[3]) for row in items(ranged)] == [(10, 5), (FIRST, 3)]


def test_offline_units_that_do_not_stack_get_one_row_each(ranged):
    add_item(ranged, 10, 42, SWORD, 2)
    add_item(ranged, 11, 42, SCROLL, 5)
    ranged.deposit_item("Aster", SWORD, 2, 0)
    ranged.deposit_item("Aster", SCROLL, 2, 3)
    ranged.deposit_item("Aster", RARE, 2, 0)
    assert [(row[2], row[3], row[4]) for row in items(ranged)[2:]] == [
        (SWORD, 1, 0), (SWORD, 1, 0), (SCROLL, 1, 3), (SCROLL, 1, 3), (RARE, 1, 0), (RARE, 1, 0),
    ]


@pytest.mark.parametrize("reason", ["units", "exhausted", "engine"])
def test_offline_falls_back_to_the_queue_when_direct_writing_is_not_possible(ranged, reason):
    quantity = 1
    if reason == "units":
        quantity = MAX_UNSTACKED_UNITS + 1
    elif reason == "exhausted":
        add_item(ranged, LAST, 44, RARE, 1)
    else:
        ranged._sql._statements["creation_storage"] = "SELECT 'items' AS table_name, 'MyISAM' AS engine"
    before = items(ranged)
    ranged.deposit_item("Aster", SWORD, quantity, 0)
    assert items(ranged) == before
    assert [(row[4], row[6]) for row in queue(ranged)] == [(quantity, "PENDING")]


def test_offline_failure_on_the_second_unit_rolls_the_first_back(ranged):
    with pytest.raises(IntegrityError):
        ranged.deposit_item("Aster", BROKEN, 2, 0)
    assert items(ranged) == [] and queue(ranged) == []


def test_offline_without_the_lock_is_unavailable_and_writes_nothing(ranged):
    ranged._sql._statements["creation_lock"] = "SELECT 0"
    with pytest.raises(CharacterServiceUnavailableError):
        ranged.deposit_item("Aster", SWORD, 1, 0)
    assert items(ranged) == [] and queue(ranged) == []


def test_unlock_failure_after_the_commit_is_not_reported_as_a_failed_delivery(ranged, monkeypatch):
    from sqlalchemy.engine import Connection

    ranged._sql._statements["creation_unlock"] = "SELECT broken_unlock"
    invalidated = []
    monkeypatch.setattr(Connection, "invalidate", lambda self, *args: invalidated.append(True))
    ranged.deposit_item("Aster", SWORD, 1, 0)
    assert invalidated == [True]
    assert len(items(ranged)) == 1
