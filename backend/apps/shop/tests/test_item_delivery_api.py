import json
from io import BytesIO

import pytest
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from PIL import Image
from rest_framework.test import APIClient

from apps.games.infrastructure.models import BagItem
from apps.server.domain.gateways import ILineageGateway, ItemModifiers
from apps.shop.infrastructure.models import ShopItem
from apps.wallet.infrastructure.models import Wallet
from common.di.bootstrap import DependencyInjection

pytestmark = pytest.mark.django_db
SHOP = "/api/v1/shared/shop/"
STAFF_SHOP = "/api/v1/staff/shop/"
WEAPON_ID = 175
AUGMENT = {"augment_option_1": 6285, "augment_option_2": 16285}
FIRE = {**AUGMENT, "element_fire": 300}
WATER = {**AUGMENT, "element_water": 300}


@pytest.fixture
def clients():
    users = get_user_model().objects
    admin = users.create_superuser("admin", email="admin@pdl.dev", password="TestPassword123")
    player = users.create_user("buyer", email="buyer@pdl.dev", password="TestPassword123")
    staff, customer = APIClient(), APIClient()
    staff.force_authenticate(user=admin)
    customer.force_authenticate(user=player)
    return staff, customer, player


@pytest.fixture
def gateway(monkeypatch):
    gateway = DependencyInjection.root().resolve(ILineageGateway)
    monkeypatch.setattr(gateway, "delivery_modifier_fields", lambda: tuple(ItemModifiers().as_dict()))
    return gateway


def create_item(staff, modifiers, enchant=12, **overrides):
    return staff.post(STAFF_SHOP, {
        "item_id": WEAPON_ID, "price": "2", "quantity": 1, "enchant": enchant, "modifiers": modifiers,
        **overrides,
    }, format="json")


def test_item_with_individual_sale_disabled_can_be_bought_only_inside_a_package(clients):
    staff, customer, player = clients
    offer = create_item(staff, {}, active=False)
    assert offer.status_code == 200, offer.data
    item = offer.data["id"]
    assert customer.get(f"{SHOP}catalog/").data == []
    individual = customer.post(f"{SHOP}cart/", {"item_id": item, "quantity": 1}, format="json")
    assert individual.status_code == 404, individual.data

    packs = "/api/v1/staff/commerce/packages/"
    pack = staff.post(packs, {
        "name": "Kit exclusivo", "total_price": "3", "items": [{"item": item, "quantity": 2}],
    }, format="json")
    assert pack.status_code == 201, pack.data
    pack_id = pack.data["id"]
    assert customer.get(f"{SHOP}commerce/packages/").data[0]["id"] == pack_id
    wallet = Wallet.objects.create(user=player, balance=6)
    added = customer.post(f"{SHOP}commerce/packages/", {"package_id": pack_id, "quantity": 2}, format="json")
    assert added.status_code == 200, added.data
    assert added.data["items"][0]["grants"][0]["quantity"] == 4
    purchased = customer.post(f"{SHOP}checkout/", format="json")
    assert purchased.status_code == 200, purchased.data
    stack = BagItem.objects.get(bag__user=player)
    assert (stack.item_id, stack.enchant, stack.quantity) == (WEAPON_ID, 12, 4)
    wallet.refresh_from_db()
    assert wallet.balance == 0

    assert staff.patch(f"{packs}{pack_id}/", {"active": False}, format="json").status_code == 200
    assert customer.get(f"{SHOP}commerce/packages/").data == []
    unavailable = customer.post(f"{SHOP}commerce/packages/", {"package_id": pack_id, "quantity": 1}, format="json")
    assert unavailable.status_code == 404


def test_shop_preserves_delivery_from_admin_and_package_to_game(clients, gateway):
    staff, customer, player = clients
    first = create_item(staff, FIRE)
    second = create_item(staff, WATER)
    assert first.status_code == second.status_code == 200, (first.data, second.data)
    item, variant = first.data["id"], second.data["id"]
    pack = staff.post("/api/v1/staff/commerce/packages/", {
        "name": "Elemental", "total_price": "3", "items": [{"item": variant, "quantity": 2}],
    }, format="json")
    assert pack.status_code == 201, pack.data
    assert pack.data["contents"][0]["modifiers"] == WATER
    catalog = customer.get(f"{SHOP}catalog/").data
    assert {(row["id"], row["enchant"]) for row in catalog} == {(item, 12), (variant, 12)}
    assert customer.get(f"{SHOP}commerce/packages/").data[0]["contents"][0]["modifiers"] == WATER

    added = customer.post(f"{SHOP}cart/", {
        "item_id": item, "quantity": 1, "enchant": 99, "modifiers": WATER,
    }, format="json")
    assert added.status_code == 200, added.data
    assert customer.post(f"{SHOP}commerce/packages/", {
        "package_id": pack.data["id"], "quantity": 1,
    }, format="json").status_code == 200
    grants = [entry["grants"][0] for entry in customer.get(f"{SHOP}commerce/quote/").data["items"]]
    assert [(row["enchant"], row["modifiers"], row["quantity"]) for row in grants] == [(12, FIRE, 1), (12, WATER, 2)]
    wallet = Wallet.objects.get(user=player)
    wallet.balance = 4
    wallet.save(update_fields=["balance"])
    assert customer.post(f"{SHOP}checkout/").status_code == 400
    assert not BagItem.objects.filter(bag__user=player).exists()
    wallet.balance = 5
    wallet.save(update_fields=["balance"])
    assert customer.post(f"{SHOP}checkout/").status_code == 200
    assert customer.post(f"{SHOP}checkout/").status_code == 400

    assert staff.put(STAFF_SHOP, {
        "id": item, "item_id": WEAPON_ID, "price": "2", "quantity": 1, "enchant": 0, "modifiers": {},
    }, format="json").status_code == 200
    history = customer.get(f"{SHOP}commerce/purchases/").data
    assert history[0]["items"][0]["grants"][0]["modifiers"] == FIRE
    bag = "/api/v1/customer/games/bag/"
    bag_items = customer.get(bag).data
    assert [(row["enchant"], row["modifiers"]) for row in sorted(bag_items, key=lambda row: row["quantity"])] == [
        (12, FIRE), (12, WATER),
    ]
    assert customer.post("/api/v1/customer/server/accounts/register/", {"password": "GamePassword123"}, format="json").status_code == 200
    char = gateway.seed_character(player.username, "SwordBearer")
    inventory = customer.get("/api/v1/customer/inventory/").data[0]["inventory_id"]
    assert customer.post(bag, {"inventory_id": inventory}, format="json").data["moved"] == 3
    assert customer.get(bag).data == []
    deposit = customer.post("/api/v1/customer/inventory/deposit/", {
        "inventory_id": inventory, "item_id": WEAPON_ID, "quantity": 1, "enchant": 12, "modifiers": FIRE,
    }, format="json")
    assert deposit.status_code == 200, deposit.data
    delivered, = gateway.list_character_items(char.char_id)
    assert (delivered.item_id, delivered.enchant, delivered.modifiers) == (WEAPON_ID, 12, ItemModifiers.from_mapping(FIRE))


@pytest.mark.parametrize("modifiers,enchant", [
    ({"augment_option_1": 6285}, 0),
    ({"element_fire": 150, "element_wind": 150}, 0),
    ({"element_dark": 65536}, 0),
    ({}, -1),
    ({}, 65536),
])
def test_rejects_invalid_delivery(clients, gateway, modifiers, enchant):
    result = create_item(clients[0], modifiers, enchant)
    assert result.status_code == 400, result.data
    assert not ShopItem.objects.exists()


def test_interlude_exposes_augment_fields_and_rejects_elemental_configuration(clients, gateway, monkeypatch):
    staff, customer, _ = clients
    monkeypatch.setattr(gateway, "delivery_modifier_fields", lambda: tuple(AUGMENT))
    assert customer.get("/api/v1/customer/server/services/").data["catalog"]["delivery_modifier_fields"] == tuple(AUGMENT)
    assert create_item(staff, AUGMENT, enchant=65535).status_code == 200
    assert create_item(staff, FIRE).status_code == 400
    assert create_item(customer, AUGMENT).status_code == 403
    assert create_item(APIClient(), AUGMENT).status_code == 401


@pytest.mark.parametrize(("elements", "status"), [
    ({"element_water": 120, "element_earth": 120, "element_holy": 120}, 200),
    ({"element_fire": 120, "element_water": 120}, 400),
    ({"element_fire": 120, "element_wind": 120, "element_holy": 120, "element_dark": 120}, 400),
])
def test_high_five_armor_accepts_up_to_three_non_opposing_elements(clients, gateway, elements, status):
    result = create_item(clients[0], elements, item_id=2416)
    assert result.status_code == status, result.data
    if status == 200:
        assert result.data["modifiers"] == elements


def test_legacy_admin_edit_keeps_delivery_values(clients, gateway):
    staff = clients[0]
    first = create_item(staff, FIRE)
    assert first.status_code == 200, first.data
    result = staff.put(STAFF_SHOP, {"id": first.data["id"], "item_id": WEAPON_ID, "price": "3"}, format="json")
    assert result.status_code == 200, result.data
    assert (result.data["enchant"], result.data["modifiers"]) == (12, FIRE)


def offer_image():
    raw = BytesIO()
    Image.new("RGB", (40, 20), "purple").save(raw, format="WEBP")
    return SimpleUploadedFile("banner.webp", raw.getvalue(), content_type="image/webp")


@pytest.mark.parametrize(("data", "field"), [
    ("{", "image"),
    ("[]", "image"),
    ('{"item_id": 175, "price": "2"}', "other_file"),
])
def test_offer_upload_rejects_malformed_multipart(clients, data, field):
    response = clients[0].post(STAFF_SHOP, {"data": data, field: offer_image()}, format="multipart")
    assert response.status_code == 400, response.data
    assert not ShopItem.objects.exists()


def test_shop_image_is_validated_and_published_for_items_and_packages(clients):
    staff, customer, _ = clients
    item = {"item_id": WEAPON_ID, "price": "2", "quantity": 1}
    invalid = SimpleUploadedFile("fake.png", b"not an image", content_type="image/png")
    assert staff.post(STAFF_SHOP, {"data": json.dumps(item), "image": invalid}).status_code == 400
    assert customer.post(STAFF_SHOP, {"data": json.dumps(item), "image": offer_image()}).status_code == 403
    created = staff.post(STAFF_SHOP, {"data": json.dumps(item), "image": offer_image()})
    assert created.status_code == 200, created.data
    assert created.data["image_url"].endswith(".png")
    assert customer.get(f"{SHOP}catalog/").data[0]["image_url"] == created.data["image_url"]

    endpoint = "/api/v1/staff/commerce/packages/"
    pack = {"name": "Kit", "total_price": "2", "items": [{"item": created.data["id"], "quantity": 1}]}
    result = staff.post(endpoint, {"data": json.dumps(pack), "image": offer_image()})
    assert result.status_code == 201, result.data
    assert customer.get(f"{SHOP}commerce/packages/").data[0]["image_url"] == result.data["image_url"]

    update = staff.put(STAFF_SHOP, {"id": created.data["id"], **item, "image": None}, format="json")
    assert update.status_code == 200, update.data
    assert customer.get(f"{SHOP}catalog/").data[0]["image_url"] is None
    changed = staff.patch(f"{endpoint}{result.data['id']}/", {"image": None}, format="json")
    assert changed.status_code == 200, changed.data
    assert "image_url" not in customer.get(f"{SHOP}commerce/packages/").data[0]
