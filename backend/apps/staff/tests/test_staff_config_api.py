import pytest
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient

User = get_user_model()


@pytest.fixture
def api():
    return APIClient()


@pytest.fixture
def player(db):
    return User.objects.create_user(username="hero", email="hero@pdl.dev", password="Secret123")


@pytest.fixture
def staff(db):
    return User.objects.create_user(
        username="gm",
        email="gm@pdl.dev",
        password="Secret123",
        is_staff=True,
        role=User.Role.ADMIN,
    )


@pytest.mark.django_db
def test_player_cannot_access_staff_panel(api, player):
    api.force_authenticate(user=player)
    response = api.get("/api/v1/staff/panel/")
    assert response.status_code == 403


@pytest.mark.django_db
def test_staff_can_update_panel_and_services(api, staff):
    api.force_authenticate(user=staff)
    panel = api.get("/api/v1/staff/panel/")
    assert panel.status_code == 200
    saved = api.put(
        "/api/v1/staff/panel/",
        {
            "name": "Imperium",
            "slogan": "Reino",
            "chronicle": "High Five",
            "description": "Servidor de testes",
            "rates": {"xp": "x10", "sp": "x10", "adena": "x5", "drop": "x3", "spoil": "x3"},
            "enchant": {"safe": "+4", "max": "+20"},
            "max_level": 85,
            "features": ["Siege", "Olympiad"],
            "notes": {"pvp": "PvP livre", "start": "Crie a conta"},
            "coming_soon": True,
            "coming_soon_show_info": True,
            "coming_soon_show_champions": False,
            "coming_soon_title": "Abertura Imperium",
            "coming_soon_subtitle": "Contagem oficial",
            "coming_soon_at": "2027-01-03T18:00:00Z",
            "staff_only_login": False,
            "allow_registration": False,
            "allow_l2_registration": False,
            "seo_title": "Imperium SEO",
            "seo_description": "Reino de testes",
            "discord_url": "https://discord.gg/imperium",
            "whatsapp_url": "https://wa.me/5511999999999",
            "facebook_url": "https://facebook.com/imperium",
            "instagram_url": "https://instagram.com/imperium",
            "youtube_url": "https://youtube.com/@imperium",
            "trailer_youtube_id": "abcdefghijk",
        },
        format="json",
    )
    assert saved.status_code == 200, saved.data
    assert saved.data["name"] == "Imperium"
    assert saved.data["slogan"] == "Reino"
    assert saved.data["coming_soon"] is True
    assert saved.data["coming_soon_show_info"] is True
    assert saved.data["coming_soon_show_champions"] is False
    assert saved.data["coming_soon_title"] == "Abertura Imperium"
    assert saved.data["coming_soon_at"].startswith("2027-01-03T18:00:00")
    assert saved.data["allow_registration"] is False
    assert saved.data["allow_l2_registration"] is False
    assert saved.data["seo_title"] == "Imperium SEO"
    assert saved.data["discord_url"] == "https://discord.gg/imperium"
    assert saved.data["whatsapp_url"] == "https://wa.me/5511999999999"
    assert saved.data["facebook_url"] == "https://facebook.com/imperium"
    assert saved.data["instagram_url"] == "https://instagram.com/imperium"
    assert saved.data["youtube_url"] == "https://youtube.com/@imperium"
    public = api.get("/api/v1/public/server/info/")
    assert public.data["name"] == "Imperium"
    assert public.data["slogan"] == "Reino"
    assert public.data["rates"]["xp"] == "x10"
    assert public.data["coming_soon"] is True
    assert public.data["coming_soon_show_info"] is True
    assert public.data["coming_soon_show_champions"] is False
    assert public.data["coming_soon_title"] == "Abertura Imperium"
    assert public.data["allow_registration"] is False
    assert public.data["allow_l2_registration"] is False
    assert public.data["staff_only_login"] is False
    assert public.data["seo_title"] == "Imperium SEO"
    assert public.data["discord_url"] == "https://discord.gg/imperium"
    assert public.data["whatsapp_url"] == "https://wa.me/5511999999999"
    assert public.data["facebook_url"] == "https://facebook.com/imperium"
    assert public.data["instagram_url"] == "https://instagram.com/imperium"
    assert public.data["youtube_url"] == "https://youtube.com/@imperium"

    prices = api.put(
        "/api/v1/staff/services/",
        [{"code": "CHANGE_NICKNAME", "name": "Nick", "price": "25.00", "active": True}],
        format="json",
    )
    assert prices.status_code == 200
    nick = next(item for item in prices.data if item["code"] == "CHANGE_NICKNAME")
    assert nick["price"] == "25.00"


@pytest.mark.django_db
def test_coming_soon_requires_launch_datetime(api, staff):
    api.force_authenticate(user=staff)
    response = api.put(
        "/api/v1/staff/panel/",
        {
            "name": "Imperium",
            "coming_soon": True,
            "coming_soon_title": "Em breve",
            "coming_soon_at": None,
        },
        format="json",
    )
    assert response.status_code == 400
    assert "lançamento" in response.data["message"].lower()


@pytest.mark.django_db
def test_staff_game_rate_is_independent_from_the_purchase_rate(api, staff):
    api.force_authenticate(user=staff)
    saved = api.put(
        "/api/v1/staff/coins/",
        {"coin_id": 57, "multiplier": "100.00", "game_units_per_coin": "1000.50"},
        format="json",
    )
    assert saved.status_code == 200, saved.data
    assert saved.data["multiplier"] == "100.00"
    assert saved.data["game_units_per_coin"] == "1000.50"

    kept = api.put("/api/v1/staff/coins/", {"coin_id": 57, "multiplier": "50.00"}, format="json")
    assert kept.status_code == 200, kept.data
    assert kept.data["game_units_per_coin"] == "1000.50"
    assert api.get("/api/v1/staff/coins/").data["game_units_per_coin"] == "1000.50"


@pytest.mark.django_db
@pytest.mark.parametrize("rate", ["0", "-1", "abc", "NaN", "Infinity", "1.234", "10000000000", ""])
def test_staff_game_rate_rejects_invalid_values_without_saving(api, staff, rate):
    api.force_authenticate(user=staff)
    api.put("/api/v1/staff/coins/", {"coin_id": 57, "game_units_per_coin": "7.00"}, format="json")

    response = api.put("/api/v1/staff/coins/", {"coin_id": 57, "game_units_per_coin": rate}, format="json")

    assert response.status_code == 400, response.data
    assert api.get("/api/v1/staff/coins/").data["game_units_per_coin"] == "7.00"


@pytest.mark.django_db
def test_player_cannot_change_game_rate(api, player):
    api.force_authenticate(user=player)
    response = api.put("/api/v1/staff/coins/", {"game_units_per_coin": "100.00"}, format="json")
    assert response.status_code == 403


@pytest.mark.django_db
def test_staff_can_update_coins_shop_and_news(api, staff):
    api.force_authenticate(user=staff)
    coins = api.put(
        "/api/v1/staff/coins/",
        {
            "name": "Gold Bar",
            "coin_id": 3470,
            "multiplier": "2.00",
            "usd_multiplier": "10.00",
            "withdraw_fee_percent": "1.50",
        },
        format="json",
    )
    assert coins.status_code == 200, coins.data
    assert coins.data["name"] == "Gold Bar"
    assert coins.data["coin_id"] == 3470
    assert coins.data["game_units_per_coin"] == "1.00"

    promo = api.put(
        "/api/v1/staff/wallet-promo/",
        {
            "percent": "20.00",
            "title": "Recarga em promoção",
            "description": "20% a mais de moedas",
            "active": True,
            "starts_at": None,
            "ends_at": None,
        },
        format="json",
    )
    assert promo.status_code == 200, promo.data
    assert promo.data["percent"] == "20.00"
    assert promo.data["title"] == "Recarga em promoção"
    assert promo.data["active"] is True
    assert promo.data["currently_active"] is True
    catalog = api.get("/api/v1/customer/payments/catalog/")
    assert catalog.status_code == 200
    assert catalog.data["promo"]["percent"] == "20.00"

    created = api.post(
        "/api/v1/staff/shop/",
        {"name": "Espada", "item_id": 1, "price": "50.00", "quantity": 2, "active": True},
        format="json",
    )
    assert created.status_code == 200, created.data
    from apps.server.infrastructure.lineage.item_catalog import item_metadata
    # O nome de catálogo escolhido pelo staff é mantido; os metadados seguem o ID.
    assert created.data["name"] == "Espada"
    assert created.data["item_metadata"]["name"] == item_metadata(1)["name"]

    news = api.post(
        "/api/v1/staff/news/",
        {
            "title": "Patch 1",
            "excerpt": "Notas",
            "body": '<p>Conteúdo do patch.</p><script>alert(1)</script>',
            "is_published": True,
        },
        format="json",
    )
    assert news.status_code == 200, news.data
    assert news.data["title"] == "Patch 1"
    assert "<script>" not in news.data["body"]
    assert "Conteúdo do patch." in news.data["body"]
    listed = api.get("/api/v1/staff/news/")
    assert listed.status_code == 200
    assert listed.data[0]["title"] == "Patch 1"


@pytest.mark.django_db
def test_staff_news_stores_and_serves_translations(api, staff):
    api.force_authenticate(user=staff)
    created = api.post(
        "/api/v1/staff/news/",
        {
            "title": "Patch 1",
            "title_en": "Patch notes",
            "title_es": "Notas del parche",
            "excerpt": "Notas",
            "excerpt_en": "Notes",
            "excerpt_es": "Notas",
            "body": "<p>Conteúdo do patch.</p>",
            "body_en": "<p>Patch content.</p>",
            "body_es": "<p>Contenido del parche.</p>",
            "is_published": True,
        },
        format="json",
    )
    assert created.status_code == 200, created.data
    assert created.data["title_en"] == "Patch notes"
    listed = api.get("/api/v1/staff/news/")
    assert listed.data[0]["body_es"] == "<p>Contenido del parche.</p>"
    english = api.get("/api/v1/public/news/?lang=en")
    assert english.data[0]["title"] == "Patch notes"
    assert "Patch content" in english.data[0]["body"]
    spanish = api.get("/api/v1/public/news/?lang=es")
    assert spanish.data[0]["title"] == "Notas del parche"


@pytest.mark.django_db
def test_me_exposes_staff_flags(api, staff):
    api.force_authenticate(user=staff)
    me = api.get("/api/v1/shared/me/")
    assert me.status_code == 200
    assert me.data["is_staff"] is True
    assert me.data["is_staff_member"] is True


@pytest.mark.django_db
def test_staff_can_manage_coin_packages_brl_and_usd(api, staff):
    api.force_authenticate(user=staff)
    created = api.post(
        "/api/v1/staff/coin-packages/",
        {
            "code": "Plus Pack",
            "name": "Plus",
            "coins": "55.00",
            "price_brl": "50.00",
            "price_usd": "9.90",
            "badge": "Mais escolhido",
            "active": True,
            "sort_order": 2,
        },
        format="json",
    )
    assert created.status_code == 200, created.data
    assert created.data["code"] == "plus-pack"
    assert created.data["price_brl"] == "50.00"
    assert created.data["price_usd"] == "9.90"
    package_id = created.data["id"]

    updated = api.put(
        "/api/v1/staff/coin-packages/",
        {
            "id": package_id,
            "code": "plus-pack",
            "name": "Plus+",
            "coins": "60.00",
            "price_brl": "55.00",
            "price_usd": "10.90",
            "badge": "Destaque",
            "active": True,
            "sort_order": 1,
        },
        format="json",
    )
    assert updated.status_code == 200, updated.data
    assert updated.data["name"] == "Plus+"
    assert updated.data["coins"] == "60.00"
    assert updated.data["price_usd"] == "10.90"

    listed = api.get("/api/v1/staff/coin-packages/")
    assert listed.status_code == 200
    assert any(row["id"] == package_id and row["name"] == "Plus+" for row in listed.data)

    catalog = api.get("/api/v1/customer/payments/catalog/")
    assert catalog.status_code == 200
    assert any(row["code"] == "plus-pack" and row["price_brl"] == "55.00" for row in catalog.data["packages"])

    removed = api.delete("/api/v1/staff/coin-packages/", {"id": package_id}, format="json")
    assert removed.status_code == 200
    assert removed.data["deleted"] is True
    remaining = api.get("/api/v1/staff/coin-packages/").data
    assert all(row["id"] != package_id for row in remaining)
    assert all(row["code"] != "plus-pack" for row in remaining)


@pytest.mark.django_db
def test_staff_can_manage_bonus_tiers_and_simulate(api, staff):
    api.force_authenticate(user=staff)

    # 1. Update wallet promo with customizable fields
    promo_resp = api.put(
        "/api/v1/staff/wallet-promo/",
        {
            "percent": "15.00",
            "title": "Mega Promo",
            "description": "Ganhe 15% extra",
            "badge": "ESPECIAL",
            "stacking_mode": "sum",
            "first_purchase_active": True,
            "first_purchase_percent": "50.00",
            "pix_bonus_percent": "5.00",
            "active": True,
        },
        format="json",
    )
    assert promo_resp.status_code == 200, promo_resp.data
    assert promo_resp.data["badge"] == "ESPECIAL"
    assert promo_resp.data["stacking_mode"] == "sum"
    assert promo_resp.data["first_purchase_active"] is True
    assert promo_resp.data["pix_bonus_percent"] == "5.00"

    # 2. Create a bonus tier
    create_resp = api.post(
        "/api/v1/staff/bonus-tiers/",
        {
            "min_amount": "100.00",
            "max_amount": "499.00",
            "percent": "10.00",
            "description": "Bônus Pro 10%",
            "order": 1,
            "active": True,
        },
        format="json",
    )
    assert create_resp.status_code == 200, create_resp.data
    tier_id = create_resp.data["id"]
    assert create_resp.data["percent"] == "10.00"

    # 3. List tiers
    list_resp = api.get("/api/v1/staff/bonus-tiers/")
    assert list_resp.status_code == 200
    assert any(row["id"] == tier_id for row in list_resp.data)

    # 4. Simulate bonus calculation
    sim_resp = api.post(
        "/api/v1/staff/bonus-simulation/",
        {
            "amount": "200.00",
            "payment_method": "pix",
            "is_first_purchase": True,
        },
        format="json",
    )
    assert sim_resp.status_code == 200, sim_resp.data
    # 200 moedas:
    # tier: 10% (20.00)
    # promo: 15% (30.00) - stacking is sum so base = 25% (50.00)
    # pix: 5% (10.00)
    # first purchase: 50% (100.00)
    # total percent: 10 + 15 + 5 + 50 = 80% -> bonus = 160.00, total = 360.00
    assert sim_resp.data["bonus"] == "160.00"
    assert sim_resp.data["total"] == "360.00"
    assert sim_resp.data["pix_bonus"] == "10.00"
    assert sim_resp.data["first_purchase_bonus"] == "100.00"

    # 5. Delete the tier
    del_resp = api.delete(f"/api/v1/staff/bonus-tiers/?id={tier_id}")
    assert del_resp.status_code == 200
    assert del_resp.data["deleted"] is True


@pytest.mark.django_db
@pytest.mark.parametrize(
    "payload",
    [
        {"min_amount": "abc", "percent": "10"},
        {"min_amount": "10", "max_amount": "xyz", "percent": "10"},
        {"min_amount": "10", "percent": "dez"},
        {"min_amount": "-1", "percent": "10"},
        {"min_amount": "100", "max_amount": "50", "percent": "10"},
        {"min_amount": "10", "percent": "101"},
    ],
)
def test_bonus_tier_rejects_invalid_values(api, staff, payload):
    api.force_authenticate(user=staff)

    response = api.post("/api/v1/staff/bonus-tiers/", payload, format="json")

    assert response.status_code == 400, response.data
    assert api.get("/api/v1/staff/bonus-tiers/").data == []


@pytest.mark.django_db
def test_bonus_simulation_treats_invalid_amount_as_zero(api, staff):
    api.force_authenticate(user=staff)

    response = api.post(
        "/api/v1/staff/bonus-simulation/",
        {"amount": "muito", "payment_method": "pix"},
        format="json",
    )

    assert response.status_code == 200, response.data
    assert response.data["amount"] == "0.00"
    assert response.data["bonus"] == "0.00"



@pytest.mark.django_db
@pytest.mark.parametrize("location", [{"x": -123, "y": -2147483648, "z": 2147483647}, None])
def test_admin_persists_unstuck_destination(api, staff, location):
    api.force_authenticate(user=staff)
    response = api.put("/api/v1/staff/panel/", {"unstuck_location": location}, format="json")
    assert response.status_code == 200, response.data
    assert api.get("/api/v1/staff/panel/").data["unstuck_location"] == location


@pytest.mark.django_db
def test_partial_unstuck_update_keeps_identity_fields(api, staff):
    api.force_authenticate(user=staff)
    identity = {"name": "Saga", "description": "Servidor de teste", "chronicle": "Interlude"}
    assert api.put("/api/v1/staff/panel/", identity, format="json").status_code == 200

    response = api.put("/api/v1/staff/panel/", {"unstuck_location": {"x": 1, "y": 2, "z": 3}}, format="json")

    assert response.status_code == 200, response.data
    panel = api.get("/api/v1/staff/panel/").data
    assert {key: panel[key] for key in identity} == identity
    assert panel["unstuck_location"] == {"x": 1, "y": 2, "z": 3}


@pytest.mark.django_db
def test_panel_update_changes_only_the_identity_field_sent(api, staff):
    api.force_authenticate(user=staff)
    assert api.put("/api/v1/staff/panel/", {"name": "Saga", "description": "Texto"}, format="json").status_code == 200

    assert api.put("/api/v1/staff/panel/", {"description": "Outro texto"}, format="json").status_code == 200

    panel = api.get("/api/v1/staff/panel/").data
    assert panel["name"] == "Saga"
    assert panel["description"] == "Outro texto"


@pytest.mark.django_db
@pytest.mark.parametrize("location", [{"x": "-", "y": 0, "z": 0}, {"x": 2147483648, "y": 0, "z": 0}, {"x": True, "y": 0, "z": 0}, {"x": 1.5, "y": 0, "z": 0}, {"x": 0}, []])
def test_admin_rejects_invalid_unstuck_destination_without_overwrite(api, staff, location):
    api.force_authenticate(user=staff)
    original = {"x": -1, "y": -2, "z": -3}
    assert api.put("/api/v1/staff/panel/", {"unstuck_location": original}, format="json").status_code == 200
    assert api.put("/api/v1/staff/panel/", {"unstuck_location": location}, format="json").status_code == 400
    assert api.get("/api/v1/staff/panel/").data["unstuck_location"] == original


@pytest.mark.django_db
def test_player_cannot_set_unstuck_destination(api, player):
    api.force_authenticate(user=player)
    assert api.put("/api/v1/staff/panel/", {"unstuck_location": {"x": -1, "y": -2, "z": -3}}, format="json").status_code == 403
