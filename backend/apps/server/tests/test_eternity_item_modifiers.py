"""Augment e atributos elementais no Eternity: leitura, retirada e entrega pela fila.

O SQLite valida o SQL do catálogo sem ``FOR UPDATE`` e com o equivalente de ``ON DUPLICATE
KEY``. Os tipos de elemento seguem o L2J: 0 fogo, 1 água, 2 vento, 3 terra, 4 sagrado, 5 trevas.
"""

import re

import pytest
from sqlalchemy import create_engine

from apps.server.domain.gateways import ItemModifiers
from apps.server.infrastructure.lineage.catalog import LineageQueryCatalog
from apps.server.infrastructure.sqlalchemy_gateway import (
    UNSUPPORTED_MODIFIERS,
    SqlAlchemyLineageGateway,
)
from common.architecture.exceptions import ValidationDomainError

pytestmark = pytest.mark.django_db

AUGMENTED = ItemModifiers(augment_option_1=6285, augment_option_2=16285)
FIRE_WEAPON = ItemModifiers(element_fire=300)
ARMOR = ItemModifiers(element_water=120, element_earth=120, element_holy=120)
FIRST, LAST = 400000000, 400000200


@pytest.fixture
def gateway(settings):
    settings.LINEAGE_QUERY_MODULE = "eternity"
    settings.LINEAGE_ALLOW_ONLINE_DELIVERY = True
    settings.LINEAGE_CREATION_ID_MIN, settings.LINEAGE_CREATION_ID_MAX = FIRST, LAST
    catalog = LineageQueryCatalog.load("eternity")
    for name in ("withdraw_character", "withdraw_stacks", "delivery_character", "deposit_stack"):
        catalog._statements[name] = re.sub(r"\s+FOR UPDATE[\s\S]*$", "", catalog[name])
    catalog._statements["deposit_item"] = catalog["deposit_item"].replace(
        "ON DUPLICATE KEY UPDATE id = id", "ON CONFLICT (order_id, line_no) DO NOTHING"
    )
    catalog._statements["deposit_storage"] = (
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name='webshop_deliveries'"
    )
    for name, sql in (("creation_lock", "SELECT 1"), ("creation_unlock", "SELECT 1"), ("creation_storage", (
        "SELECT 'characters' AS table_name, 'InnoDB' AS engine UNION ALL SELECT 'items', 'InnoDB'"
    ))):
        catalog._statements[name] = sql
    engine = create_engine("sqlite://")
    with engine.begin() as connection:
        for sql in (
            "CREATE TABLE characters (charId INTEGER PRIMARY KEY, account_name TEXT, char_name TEXT, online INTEGER)",
            (
                "CREATE TABLE items (owner_id INTEGER, object_id INTEGER PRIMARY KEY, item_id INTEGER, count INTEGER, "
                "enchant_level INTEGER, loc TEXT, loc_data INTEGER, mana_left INTEGER DEFAULT -1, "
                "time INTEGER DEFAULT -1, agathion_energy INTEGER DEFAULT -1, is_event INTEGER DEFAULT 0)"
            ),
            "CREATE TABLE item_attributes (itemId INTEGER PRIMARY KEY, augAttributes INTEGER)",
            "CREATE TABLE item_elementals (itemId INTEGER, elemType INTEGER, elemValue INTEGER, PRIMARY KEY (itemId, elemType))",
            "CREATE TABLE item_special_abilities (objectId INTEGER)",
            "CREATE TABLE pets (item_obj_id INTEGER)",
            (
                "CREATE TABLE webshop_deliveries (id INTEGER PRIMARY KEY, order_id TEXT NOT NULL, line_no INTEGER NOT NULL, "
                "char_id INTEGER, item_id INTEGER, quantity INTEGER, enchant_level INTEGER, "
                "augment_option_1 INTEGER, augment_option_2 INTEGER, element_fire INTEGER, element_water INTEGER, "
                "element_wind INTEGER, element_earth INTEGER, element_holy INTEGER, element_dark INTEGER, "
                "status TEXT NOT NULL DEFAULT 'PENDING', UNIQUE (order_id, line_no))"
            ),
            "INSERT INTO characters VALUES (42, 'hero', 'Aster', 0), (44, 'hero', 'Castor', 1)",
            # 10 e 11: a mesma arma +16, uma com augment; 12: arma de fogo; 13: armadura com três
            # elementos; 14: augment -1, que o jogo grava para "sem augment"; 15: equipada.
            (
                "INSERT INTO items (owner_id, object_id, item_id, count, enchant_level, loc, loc_data) VALUES "
                "(42, 10, 16156, 1, 16, 'INVENTORY', 0), (42, 11, 16156, 1, 16, 'INVENTORY', 0), "
                "(42, 12, 15992, 1, 16, 'INVENTORY', 0), (42, 13, 15578, 1, 16, 'WAREHOUSE', 0), "
                "(42, 14, 1462, 1, 0, 'INVENTORY', 0), (42, 15, 16168, 1, 16, 'PAPERDOLL', 6)"
            ),
            "INSERT INTO item_attributes VALUES (11, 1067260045), (14, -1), (15, 1067260045)",
            "INSERT INTO item_elementals VALUES (12, 0, 300), (13, 1, 120), (13, 3, 120), (13, 4, 120), (15, 5, 120)",
        ):
            connection.exec_driver_sql(sql)
    gateway = SqlAlchemyLineageGateway(catalog)
    gateway._engine = engine
    yield gateway
    engine.dispose()


def scalar_rows(gateway, sql):
    with gateway._engine.connect() as connection:
        return [tuple(row) for row in connection.exec_driver_sql(sql)]


def test_lists_augment_and_each_element_per_item(gateway):
    items = {(item.item_id, item.modifiers) for item in gateway.list_character_items(42)}
    assert items == {
        (16156, ItemModifiers()), (16156, AUGMENTED), (15992, FIRE_WEAPON), (15578, ARMOR), (1462, ItemModifiers()),
    }
    equipped, = gateway.list_character_equipment(42)
    assert equipped.modifiers == ItemModifiers(augment_option_1=6285, augment_option_2=16285, element_dark=120)


def test_withdraws_only_the_exemplar_with_the_requested_modifiers_and_its_rows(gateway):
    withdrawn = gateway.withdraw_item(42, 16156, 1, 16, "hero", modifiers=AUGMENTED)
    assert withdrawn.modifiers == AUGMENTED
    assert scalar_rows(gateway, "SELECT object_id FROM items WHERE item_id = 16156") == [(10,)]
    assert scalar_rows(gateway, "SELECT itemId FROM item_attributes ORDER BY itemId") == [(14,), (15,)]

    gateway.withdraw_item(42, 15578, 1, 16, "hero", modifiers=ARMOR)
    assert scalar_rows(gateway, "SELECT DISTINCT itemId FROM item_elementals ORDER BY itemId") == [(12,), (15,)]


def test_plain_withdrawal_never_takes_an_exemplar_with_modifiers(gateway):
    gateway.withdraw_item(42, 16156, 1, 16, "hero")
    assert scalar_rows(gateway, "SELECT object_id FROM items WHERE item_id = 16156") == [(11,)]
    with pytest.raises(ValidationDomainError):
        gateway.withdraw_item(42, 15992, 1, 16, "hero")
    with pytest.raises(ValidationDomainError):
        gateway.withdraw_item(42, 15992, 1, 16, "hero", modifiers=ItemModifiers(element_fire=120))
    assert len(scalar_rows(gateway, "SELECT * FROM item_elementals")) == 5


@pytest.mark.parametrize("name,char_id", [("Aster", 42), ("Castor", 44)])
def test_items_with_modifiers_always_go_through_the_queue(gateway, name, char_id):
    gateway.deposit_item(name, 16156, 1, 16, "aug", modifiers=AUGMENTED)
    gateway.deposit_item(name, 15578, 1, 16, "armor", modifiers=ARMOR)
    assert scalar_rows(gateway, "SELECT order_id, char_id, item_id, enchant_level, augment_option_1, augment_option_2, "
                       "element_fire, element_water, element_wind, element_earth, element_holy, element_dark, status "
                       "FROM webshop_deliveries ORDER BY id") == [
        ("pdl:aug", char_id, 16156, 16, 6285, 16285, 0, 0, 0, 0, 0, 0, "PENDING"),
        ("pdl:armor", char_id, 15578, 16, 0, 0, 0, 120, 0, 120, 120, 0, "PENDING"),
    ]
    assert scalar_rows(gateway, f"SELECT COUNT(*) FROM items WHERE object_id >= {FIRST}") == [(0,)]


def test_plain_offline_item_still_goes_straight_into_items(gateway):
    gateway.deposit_item("Aster", 16156, 1, 16)
    assert scalar_rows(gateway, f"SELECT enchant_level FROM items WHERE object_id = {FIRST}") == [(16,)]
    assert scalar_rows(gateway, "SELECT COUNT(*) FROM webshop_deliveries") == [(0,)]


def test_items_with_modifiers_are_refused_without_the_queue(gateway):
    with gateway._engine.begin() as connection:
        connection.exec_driver_sql("DROP TABLE webshop_deliveries")
    for name in ("Aster", "Castor"):
        with pytest.raises(ValidationDomainError, match="augment"):
            gateway.deposit_item(name, 16156, 1, 16, modifiers=AUGMENTED)
    assert scalar_rows(gateway, f"SELECT COUNT(*) FROM items WHERE object_id >= {FIRST}") == [(0,)]


def test_dialect_without_modifier_columns_refuses_before_connecting(gateway, monkeypatch):
    gateway._sql._statements["deposit_item"] = LineageQueryCatalog.load("mobius")["deposit_item"]
    monkeypatch.setattr(gateway, "_engine_or_create", lambda: pytest.fail("Não deve abrir conexão."))
    with pytest.raises(ValidationDomainError) as error:
        gateway.deposit_item("Aster", 16156, 1, 16, modifiers=AUGMENTED)
    assert str(error.value) == UNSUPPORTED_MODIFIERS


def test_negative_modifier_is_rejected(gateway):
    with pytest.raises(ValidationDomainError):
        gateway.deposit_item("Aster", 16156, 1, 16, modifiers=ItemModifiers(element_fire=-1))
