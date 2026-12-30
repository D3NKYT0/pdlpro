"""API e store do configurador de integrações (cifrado + hot-apply)."""

from __future__ import annotations

import pytest
from django.core import mail
from django.core.cache import cache
from django.urls import reverse
from rest_framework.test import APIClient

from apps.accounts.infrastructure.models import User
from apps.server.infrastructure.sqlalchemy_gateway import SqlAlchemyLineageGateway
from apps.staff.domain.integrations import CLEAR_SENTINEL, SECTION_PAYMENTS
from apps.staff.infrastructure.integrations import (
    REV_CACHE_KEY,
    DjangoIntegrationConfigStore,
    DjangoRuntimeSettingsApplier,
)
from apps.staff.infrastructure.models import IntegrationSettings
from common.crypto import field_cipher_from_settings
from common.secrets_env import fingerprint


@pytest.fixture
def api():
    return APIClient()


@pytest.fixture
def hosts(settings):
    settings.ALLOWED_HOSTS = ["painel.example.com", "testserver", "localhost"]
    return settings


@pytest.fixture
def superuser(db):
    return User.objects.create_superuser(
        username="ops",
        email="ops@pdl.dev",
        password="Secret123!",
    )


@pytest.fixture
def staff_user(db):
    return User.objects.create_user(
        username="gm",
        email="gm@pdl.dev",
        password="Secret123!",
        is_staff=True,
    )


@pytest.fixture(autouse=True)
def _reset_overlay_state(settings):
    import apps.staff.infrastructure.integrations as mod

    mod._local_rev = 0
    mod._boot_defaults = None
    mod._process_bootstrapped = False
    yield
    mod._local_rev = 0
    mod._boot_defaults = None
    mod._process_bootstrapped = False


@pytest.mark.django_db
def test_integrations_status_requires_superuser(api, staff_user, superuser, hosts):
    url = reverse("staff-integrations-status")
    api.force_authenticate(staff_user)
    assert api.get(url).status_code == 403
    api.force_authenticate(superuser)
    response = api.get(url)
    assert response.status_code == 200
    body = response.json()
    assert "payments" in body
    assert "lineage" in body
    assert "smtp" in body
    assert "oauth" in body
    assert "denkynho" in body
    assert "storage" in body
    assert "observability" in body
    assert "revision" in body


@pytest.mark.django_db
def test_get_never_returns_secret_plaintext(api, superuser, hosts, settings):
    settings.STRIPE_SECRET_KEY = "sk_live_should_not_leak"
    store = DjangoIntegrationConfigStore()
    store.save_section(
        SECTION_PAYMENTS,
        {
            "STRIPE_SECRET_KEY": "sk_test_sealed_value",
            "STRIPE_ACTIVATE_PAYMENTS": True,
        },
    )
    DjangoRuntimeSettingsApplier(store).apply_section(SECTION_PAYMENTS)

    api.force_authenticate(superuser)
    body = api.get(reverse("staff-integrations-status")).json()
    payload = str(body)
    assert "sk_test_sealed_value" not in payload
    assert "sk_live_should_not_leak" not in payload
    stripe = next(f for f in body["payments"]["fields"] if f["key"] == "STRIPE_SECRET_KEY")
    assert stripe["configured"] is True
    assert stripe["fingerprint"] == fingerprint("sk_test_sealed_value")
    assert stripe.get("value") in (None, "")


@pytest.mark.django_db
def test_patch_keep_clear_replace(api, superuser, hosts, settings):
    settings.STRIPE_SECRET_KEY = "sk_env_default"
    api.force_authenticate(superuser)
    url = reverse("staff-integrations-section", kwargs={"section": "payments"})

    r1 = api.patch(
        url,
        {"STRIPE_SECRET_KEY": "sk_new", "STRIPE_ACTIVATE_PAYMENTS": True},
        format="json",
    )
    assert r1.status_code == 200, r1.content
    assert settings.STRIPE_SECRET_KEY == "sk_new"
    assert settings.STRIPE_ACTIVATE_PAYMENTS is True

    r2 = api.patch(url, {"STRIPE_SECRET_KEY": ""}, format="json")
    assert r2.status_code == 200
    assert settings.STRIPE_SECRET_KEY == "sk_new"

    r3 = api.patch(url, {"STRIPE_SECRET_KEY": CLEAR_SENTINEL}, format="json")
    assert r3.status_code == 200
    assert settings.STRIPE_SECRET_KEY == "sk_env_default"

    row = IntegrationSettings.objects.get(pk=1)
    assert row.payments_blob
    cipher = field_cipher_from_settings()
    assert "sk_new" not in row.payments_blob
    assert "sk_new" not in cipher.unseal_text(row.payments_blob)


@pytest.mark.django_db
def test_smtp_test_subject_uses_project_name(api, superuser, hosts, settings):
    from apps.server.infrastructure.models import IndexConfig

    settings.EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"
    settings.PROJECT_TITLE = "Saga Env"
    IndexConfig.objects.create(name="Imperium", is_active=True)
    api.force_authenticate(superuser)
    response = api.post(reverse("staff-integrations-test", kwargs={"section": "smtp"}), {}, format="json")
    assert response.status_code == 200, response.content
    assert mail.outbox[0].subject == "Imperium — teste SMTP"


@pytest.mark.django_db
def test_smtp_test_sends_mail(api, superuser, hosts, settings):
    settings.EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"
    api.force_authenticate(superuser)
    response = api.post(
        reverse("staff-integrations-test", kwargs={"section": "smtp"}),
        {},
        format="json",
    )
    assert response.status_code == 200, response.content
    body = response.json()
    assert body["ok"] is True
    assert len(mail.outbox) == 1
    assert mail.outbox[0].to == [superuser.email]


@pytest.mark.django_db
def test_smtp_console_mock_explains_no_real_mail_sent(api, superuser, hosts, settings):
    settings.EMAIL_BACKEND = "django.core.mail.backends.console.EmailBackend"
    api.force_authenticate(superuser)
    response = api.post(
        reverse("staff-integrations-test", kwargs={"section": "smtp"}),
        {},
        format="json",
    )
    assert response.status_code == 200, response.content
    body = response.json()
    assert body["ok"] is True
    assert "Mock" in body["message"]



@pytest.mark.django_db
def test_payments_test_rejects_active_without_key(api, superuser, hosts, settings):
    settings.STRIPE_SECRET_KEY = ""
    settings.STRIPE_ACTIVATE_PAYMENTS = True
    settings.MERCADO_PAGO_ACCESS_TOKEN = ""
    settings.MERCADO_PAGO_ACTIVATE_PAYMENTS = False
    api.force_authenticate(superuser)
    response = api.post(
        reverse("staff-integrations-test", kwargs={"section": "payments"}),
        {},
        format="json",
    )
    assert response.status_code == 200
    assert response.json()["ok"] is False


@pytest.mark.django_db
def test_oauth_test_rejects_incomplete_pair(api, superuser, hosts, settings):
    settings.GOOGLE_CLIENT_ID = "google-id"
    settings.GOOGLE_CLIENT_SECRET = ""
    settings.DISCORD_CLIENT_ID = ""
    settings.DISCORD_CLIENT_SECRET = ""
    settings.HCAPTCHA_SITE_KEY = ""
    settings.HCAPTCHA_SECRET_KEY = ""
    settings.HCAPTCHA_ENABLED = False
    api.force_authenticate(superuser)
    response = api.post(
        reverse("staff-integrations-test", kwargs={"section": "oauth"}),
        {},
        format="json",
    )
    assert response.status_code == 200
    body = response.json()
    assert body["ok"] is False


@pytest.mark.django_db
def test_oauth_patch_enables_hcaptcha(api, superuser, hosts, settings):
    settings.HCAPTCHA_SITE_KEY = ""
    settings.HCAPTCHA_SECRET_KEY = ""
    settings.HCAPTCHA_ENABLED = False
    api.force_authenticate(superuser)
    response = api.patch(
        reverse("staff-integrations-section", kwargs={"section": "oauth"}),
        {
            "HCAPTCHA_SITE_KEY": "site-public",
            "HCAPTCHA_SECRET_KEY": "secret-private",
        },
        format="json",
    )
    assert response.status_code == 200, response.content
    assert settings.HCAPTCHA_ENABLED is True
    oauth = next(f for f in response.json()["oauth"]["fields"] if f["key"] == "HCAPTCHA_SECRET_KEY")
    assert oauth["configured"] is True
    assert "secret-private" not in str(response.json())


@pytest.mark.django_db
def test_applier_bumps_revision_and_refresh_reapplies(settings):
    import apps.staff.infrastructure.integrations as mod

    store = DjangoIntegrationConfigStore()
    applier = DjangoRuntimeSettingsApplier(store)
    store.save_section(SECTION_PAYMENTS, {"STRIPE_PUBLISHABLE_KEY": "pk_rev_1"})
    rev1 = applier.apply_section(SECTION_PAYMENTS)
    assert settings.STRIPE_PUBLISHABLE_KEY == "pk_rev_1"
    assert rev1 >= 1

    store.save_section(SECTION_PAYMENTS, {"STRIPE_PUBLISHABLE_KEY": "pk_rev_2"})
    # Simulate another worker bumping the cache without local apply
    cache.set(REV_CACHE_KEY, rev1 + 5, timeout=None)
    mod._local_rev = rev1
    mod._process_bootstrapped = True
    assert applier.refresh_if_stale() is True
    assert settings.STRIPE_PUBLISHABLE_KEY == "pk_rev_2"


@pytest.mark.django_db
def test_denkynho_patch_model_and_provider(api, superuser, hosts, settings):
    settings.DENKYNHO_LLM_ENABLED = False
    settings.DENKYNHO_LLM_PROVIDER = "ollama"
    settings.DENKYNHO_LLM_MODEL = "qwen3.5:4b"
    api.force_authenticate(superuser)
    response = api.patch(
        reverse("staff-integrations-section", kwargs={"section": "denkynho"}),
        {
            "DENKYNHO_LLM_ENABLED": True,
            "DENKYNHO_LLM_PROVIDER": "remote",
            "DENKYNHO_LLM_MODEL": "gpt-4o-mini",
            "DENKYNHO_LLM_API_URL": "https://api.openai.com/v1",
            "DENKYNHO_LLM_API_KEY": "sk-test-not-leaked",
        },
        format="json",
    )
    assert response.status_code == 200, response.content
    assert settings.DENKYNHO_LLM_ENABLED is True
    assert settings.DENKYNHO_LLM_PROVIDER == "remote"
    assert settings.DENKYNHO_LLM_MODEL == "gpt-4o-mini"
    assert settings.DENKYNHO_LLM_API_URL == "https://api.openai.com/v1"
    assert "sk-test-not-leaked" not in str(response.json())
    model = next(f for f in response.json()["denkynho"]["fields"] if f["key"] == "DENKYNHO_LLM_MODEL")
    assert model["value"] == "gpt-4o-mini"


@pytest.mark.django_db
def test_storage_patch_toggles_s3_backend(api, superuser, hosts, settings):
    settings.USE_S3 = False
    api.force_authenticate(superuser)
    response = api.patch(
        reverse("staff-integrations-section", kwargs={"section": "storage"}),
        {
            "USE_S3": True,
            "AWS_ACCESS_KEY_ID": "akid",
            "AWS_SECRET_ACCESS_KEY": "secret",
            "AWS_STORAGE_BUCKET_NAME": "pdl-media",
            "AWS_S3_ENDPOINT_URL": "https://example.r2.cloudflarestorage.com",
            "AWS_S3_CUSTOM_DOMAIN": "cdn.example.com",
            "AWS_LOCATION": "media",
        },
        format="json",
    )
    assert response.status_code == 200, response.content
    assert settings.USE_S3 is True
    assert settings.STORAGES["default"]["BACKEND"] == "common.storage_s3.MediaStorage"
    assert settings.MEDIA_URL.startswith("https://cdn.example.com/")
    assert "secret" not in str(response.json())


@pytest.mark.django_db
def test_payments_patch_brl_method_priority(api, superuser, hosts, settings):
    api.force_authenticate(superuser)
    response = api.patch(
        reverse("staff-integrations-section", kwargs={"section": "payments"}),
        {"PAYMENT_BRL_METHOD_PRIORITY": " Stripe "},
        format="json",
    )
    assert response.status_code == 200, response.content
    assert settings.PAYMENT_BRL_METHOD_PRIORITY == "stripe"
    body = api.get(reverse("staff-integrations-status")).json()
    field = next(item for item in body["payments"]["fields"] if item["key"] == "PAYMENT_BRL_METHOD_PRIORITY")
    assert field["value"] == "stripe"

    rejected = api.patch(
        reverse("staff-integrations-section", kwargs={"section": "payments"}),
        {"PAYMENT_BRL_METHOD_PRIORITY": "paypal"},
        format="json",
    )
    assert rejected.status_code == 400
    assert settings.PAYMENT_BRL_METHOD_PRIORITY == "stripe"


@pytest.mark.django_db
def test_payments_patch_methods_list(api, superuser, hosts, settings):
    api.force_authenticate(superuser)
    response = api.patch(
        reverse("staff-integrations-section", kwargs={"section": "payments"}),
        {"PAYMENT_METHODS": "stripe, mercadopago", "COINS_PER_USD": "7.50"},
        format="json",
    )
    assert response.status_code == 200, response.content
    assert settings.PAYMENT_METHODS == ["stripe", "mercadopago"]
    assert settings.COINS_PER_USD == "7.50"


@pytest.mark.django_db
def test_storage_test_local_ok(api, superuser, hosts, settings):
    settings.USE_S3 = False
    api.force_authenticate(superuser)
    response = api.post(
        reverse("staff-integrations-test", kwargs={"section": "storage"}),
        {},
        format="json",
    )
    assert response.status_code == 200
    assert response.json()["ok"] is True


def test_lineage_gateway_reset_engine_disposes_pool():
    class _FakeEngine:
        def __init__(self):
            self.disposed = False

        def dispose(self):
            self.disposed = True

    gateway = SqlAlchemyLineageGateway(queries={})  # type: ignore[arg-type]
    fake = _FakeEngine()
    gateway._engine = fake  # type: ignore[assignment]
    gateway.reset_engine()
    assert fake.disposed is True
    assert gateway._engine is None


@pytest.mark.django_db
def test_analytics_patch_and_probe(api, superuser, hosts, settings):
    api.force_authenticate(superuser)
    # 1. Patch analytics
    response = api.patch(
        reverse("staff-integrations-section", kwargs={"section": "analytics"}),
        {
            "VITE_GTAG_ID": "G-TEST12345",
            "VITE_GTM_ID": "GTM-TEST99",
            "VITE_META_PIXEL_ID": "123456789012345",
        },
        format="json",
    )
    assert response.status_code == 200, response.content
    assert settings.VITE_GTAG_ID == "G-TEST12345"
    assert settings.VITE_GTM_ID == "GTM-TEST99"
    assert settings.VITE_META_PIXEL_ID == "123456789012345"

    # 2. Test probe
    test_res = api.post(
        reverse("staff-integrations-test", kwargs={"section": "analytics"}),
        {},
        format="json",
    )
    assert test_res.status_code == 200
    assert test_res.json()["ok"] is True
    assert "3 ativo(s)" in test_res.json()["message"]


@pytest.mark.django_db
def test_analytics_panel_overrides_environment_and_keeps_explicit_clear_in_public_info(api, superuser, hosts, settings):
    settings.VITE_GTAG_ID = "G-ENVIRONMENT"
    settings.VITE_GTM_ID = "GTM-ENVIRONMENT"
    api.force_authenticate(superuser)
    endpoint = reverse("staff-integrations-section", kwargs={"section": "analytics"})
    response = api.patch(endpoint, {"VITE_GTAG_ID": "", "VITE_GTM_ID": "GTM-PANEL"}, format="json")
    assert response.status_code == 200
    public = APIClient().get("/api/v1/public/server/info/")
    assert public.status_code == 200
    assert public.data["gtag_id"] == ""
    assert public.data["gtm_id"] == "GTM-PANEL"
    # A leitura seguinte não restaura o valor do ambiente nem acumula IDs.
    assert APIClient().get("/api/v1/public/server/info/").data["gtag_id"] == ""


@pytest.mark.django_db
def test_payments_mercadopago_options_patch_and_probe(api, superuser, hosts, settings):
    api.force_authenticate(superuser)

    # 1. Patch Mercado Pago options
    response = api.patch(
        reverse("staff-integrations-section", kwargs={"section": "payments"}),
        {
            "MERCADO_PAGO_ENABLE_PIX": True,
            "MERCADO_PAGO_ENABLE_BOLETO": False,
            "MERCADO_PAGO_ENABLE_CREDIT_CARD": False,
            "MERCADO_PAGO_ENABLE_DEBIT_CARD": False,
        },
        format="json",
    )
    assert response.status_code == 200, response.content
    assert settings.MERCADO_PAGO_ENABLE_PIX is True
    assert settings.MERCADO_PAGO_ENABLE_BOLETO is False
    assert settings.MERCADO_PAGO_ENABLE_CREDIT_CARD is False
    assert settings.MERCADO_PAGO_ENABLE_DEBIT_CARD is False

    # Status returns boolean fields
    body = api.get(reverse("staff-integrations-status")).json()
    pix_field = next(f for f in body["payments"]["fields"] if f["key"] == "MERCADO_PAGO_ENABLE_PIX")
    assert pix_field["value"] is True
    boleto_field = next(f for f in body["payments"]["fields"] if f["key"] == "MERCADO_PAGO_ENABLE_BOLETO")
    assert boleto_field["value"] is False

    # 2. Test probe fails if active but all options disabled
    settings.MERCADO_PAGO_ACTIVATE_PAYMENTS = True
    settings.MERCADO_PAGO_ACCESS_TOKEN = "mp-token"
    settings.MERCADO_PAGO_ENABLE_PIX = False
    test_res = api.post(
        reverse("staff-integrations-test", kwargs={"section": "payments"}),
        {},
        format="json",
    )
    assert test_res.status_code == 200
    assert test_res.json()["ok"] is False
    assert "Mercado Pago não possui nenhuma forma de pagamento habilitada" in test_res.json()["message"]




@pytest.mark.django_db
@pytest.mark.parametrize("enabled", [False, True])
def test_online_delivery_setting_is_persisted_applied_and_reported(api, superuser, hosts, settings, enabled):
    settings.LINEAGE_ALLOW_ONLINE_DELIVERY = not enabled
    api.force_authenticate(superuser)
    url = reverse("staff-integrations-section", kwargs={"section": "lineage"})
    response = api.patch(url, {"LINEAGE_ALLOW_ONLINE_DELIVERY": enabled}, format="json")
    assert response.status_code == 200, response.content
    assert settings.LINEAGE_ALLOW_ONLINE_DELIVERY is enabled
    assert DjangoIntegrationConfigStore().load_section("lineage")["LINEAGE_ALLOW_ONLINE_DELIVERY"] is enabled
    body = api.get(reverse("staff-integrations-status")).json()
    field = next(field for field in body["lineage"]["fields"] if field["key"] == "LINEAGE_ALLOW_ONLINE_DELIVERY")
    assert field["value"] is enabled


@pytest.mark.django_db
@pytest.mark.parametrize("actor", ["anonymous", "staff", "superuser"])
def test_online_delivery_setting_rejects_unauthorized_or_invalid_value(api, staff_user, superuser, hosts, settings, actor):
    settings.LINEAGE_ALLOW_ONLINE_DELIVERY = False
    if actor != "anonymous":
        api.force_authenticate(superuser if actor == "superuser" else staff_user)
    url = reverse("staff-integrations-section", kwargs={"section": "lineage"})
    response = api.patch(url, {"LINEAGE_ALLOW_ONLINE_DELIVERY": "invalid" if actor == "superuser" else True}, format="json")
    assert response.status_code == (400 if actor == "superuser" else 401 if actor == "anonymous" else 403), response.content
    assert settings.LINEAGE_ALLOW_ONLINE_DELIVERY is False
    assert "LINEAGE_ALLOW_ONLINE_DELIVERY" not in DjangoIntegrationConfigStore().load_section("lineage")


@pytest.mark.django_db
def test_payment_descriptions_persist_and_apply(api, superuser, hosts, settings):
    api.force_authenticate(superuser)
    values = {"WALLET_DISPLAY_NAME": "Banco Cliente A", "STRIPE_PAYMENT_DESCRIPTION": "Créditos Stripe", "MERCADO_PAGO_PAYMENT_DESCRIPTION": "Créditos Pix", "MERCADO_PAGO_STATEMENT_DESCRIPTOR": "CLIENTE UM"}
    response = api.patch(reverse("staff-integrations-section", kwargs={"section": "payments"}), values, format="json")
    assert response.status_code == 200
    fields = {field["key"]: field["value"] for field in response.json()["payments"]["fields"]}
    for key, value in values.items():
        assert fields[key] == value
        assert getattr(settings, key) == value
    assert DjangoIntegrationConfigStore().load_section(SECTION_PAYMENTS) == values
    wallet = api.get("/api/v1/shared/wallet/")
    assert wallet.status_code == 200
    assert wallet.data["display_name"] == "Banco Cliente A"


@pytest.mark.django_db
@pytest.mark.parametrize("actor, descriptor, expected", [("superuser", "A" * 14, 400), ("superuser", "A" * 13, 200), ("superuser", "", 200), ("staff", "CLIENTE UM", 403), ("anonymous", "CLIENTE UM", 401)])
def test_statement_descriptor_validation_and_access(api, superuser, staff_user, hosts, actor, descriptor, expected):
    if actor != "anonymous":
        api.force_authenticate(superuser if actor == "superuser" else staff_user)
    response = api.patch(reverse("staff-integrations-section", kwargs={"section": "payments"}), {"MERCADO_PAGO_STATEMENT_DESCRIPTOR": descriptor}, format="json")
    assert response.status_code == expected
    saved = DjangoIntegrationConfigStore().load_section(SECTION_PAYMENTS)
    if expected == 200:
        assert saved["MERCADO_PAGO_STATEMENT_DESCRIPTOR"] == descriptor
    else:
        assert "MERCADO_PAGO_STATEMENT_DESCRIPTOR" not in saved


@pytest.mark.django_db
@pytest.mark.parametrize("actor, name, expected", [("superuser", "A" * 81, 400), ("superuser", "A" * 80, 200), ("superuser", "  Meu Banco  ", 200), ("superuser", "", 200), ("staff", "Banco Cliente A", 403), ("anonymous", "Banco Cliente A", 401)])
def test_wallet_display_name_validation_and_access(api, superuser, staff_user, hosts, actor, name, expected):
    if actor != "anonymous":
        api.force_authenticate(superuser if actor == "superuser" else staff_user)
    response = api.patch(reverse("staff-integrations-section", kwargs={"section": "payments"}), {"WALLET_DISPLAY_NAME": name}, format="json")
    assert response.status_code == expected
    saved = DjangoIntegrationConfigStore().load_section(SECTION_PAYMENTS)
    if expected == 200:
        assert saved["WALLET_DISPLAY_NAME"] == name.strip()
    else:
        assert "WALLET_DISPLAY_NAME" not in saved


@pytest.mark.django_db
def test_clear_wallet_display_name_restores_theme_fallback(api, superuser, hosts):
    api.force_authenticate(superuser)
    url = reverse("staff-integrations-section", kwargs={"section": "payments"})
    assert api.patch(url, {"WALLET_DISPLAY_NAME": "Banco Cliente A"}, format="json").status_code == 200
    assert api.patch(url, {"WALLET_DISPLAY_NAME": ""}, format="json").status_code == 200
    assert api.get("/api/v1/shared/wallet/").data["display_name"] == ""


@pytest.mark.django_db
@pytest.mark.parametrize("actor,name,expected", [
    ("superuser", "Blablabla Coin", 200), ("superuser", "A" * 40, 200),
    ("superuser", "A" * 41, 400), ("superuser", "  Saga Coin  ", 200),
    ("superuser", "<script>", 400), ("superuser", "{{name}}", 400),
    ("superuser", "Bad\nCoin", 400), ("staff", "Coin", 403), ("anonymous", "Coin", 401),
])
def test_coin_name_validation_and_access(api, superuser, staff_user, hosts, actor, name, expected):
    if actor != "anonymous":
        api.force_authenticate(superuser if actor == "superuser" else staff_user)
    url = reverse("staff-integrations-section", kwargs={"section": "payments"})
    response = api.patch(url, {"WALLET_COIN_NAME": name}, format="json")
    assert response.status_code == expected
    stored = DjangoIntegrationConfigStore().load_section(SECTION_PAYMENTS)
    if expected == 200:
        assert stored["WALLET_COIN_NAME"] == name.strip()
        assert api.get("/api/v1/public/server/info/").data["coin_name"] == name.strip()
        assert api.get("/api/v1/shared/wallet/").data["coin_name"] == name.strip()
    else:
        assert "WALLET_COIN_NAME" not in stored


@pytest.mark.django_db
def test_coin_name_clear_does_not_change_wallet_balances(api, superuser, hosts):
    api.force_authenticate(superuser)
    url = reverse("staff-integrations-section", kwargs={"section": "payments"})
    before = api.get("/api/v1/shared/wallet/").data
    assert api.patch(url, {"WALLET_COIN_NAME": "Blablabla Coin"}, format="json").status_code == 200
    assert api.patch(url, {"WALLET_COIN_NAME": ""}, format="json").status_code == 200
    after = api.get("/api/v1/shared/wallet/").data
    assert after["coin_name"] == ""
    assert after["balance"] == before["balance"]
    assert after["bonus_balance"] == before["bonus_balance"]


@pytest.mark.django_db
@pytest.mark.parametrize("key", ["STRIPE_CHECKOUT_MODE", "MERCADO_PAGO_CHECKOUT_MODE"])
@pytest.mark.parametrize("actor,mode,expected", [("superuser", "redirect", 200), ("superuser", "embedded", 200), ("superuser", "invalid", 400), ("superuser", "", 400), ("staff", "redirect", 403), ("anonymous", "redirect", 401)])
def test_checkout_mode_configuration(api, superuser, staff_user, hosts, settings, key, actor, mode, expected):
    if actor != "anonymous":
        api.force_authenticate(superuser if actor == "superuser" else staff_user)
    response = api.patch(reverse("staff-integrations-section", kwargs={"section": "payments"}), {key: mode}, format="json")
    assert response.status_code == expected
    stored = DjangoIntegrationConfigStore().load_section(SECTION_PAYMENTS)
    if expected == 200:
        assert stored[key] == mode
        assert getattr(settings, key) == mode
    else:
        assert key not in stored


@pytest.mark.django_db
def test_payments_patch_wallet_feature_switches(api, superuser, hosts, settings):
    api.force_authenticate(superuser)
    response = api.patch(
        reverse("staff-integrations-section", kwargs={"section": "payments"}),
        {
            "WALLET_CUSTOM_AMOUNT_ENABLED": False,
            "WALLET_PLAYER_TRANSFER_ENABLED": False,
            "WALLET_GAME_WITHDRAW_ENABLED": False,
            "WALLET_CUSTOM_AMOUNT_MIN_COINS": "10",
            "WALLET_CUSTOM_AMOUNT_MAX_COINS": "500",
        },
        format="json",
    )
    assert response.status_code == 200, response.content
    assert settings.WALLET_CUSTOM_AMOUNT_ENABLED is False
    assert settings.WALLET_PLAYER_TRANSFER_ENABLED is False
    assert settings.WALLET_GAME_WITHDRAW_ENABLED is False
    assert (settings.WALLET_CUSTOM_AMOUNT_MIN_COINS, settings.WALLET_CUSTOM_AMOUNT_MAX_COINS) == (10, 500)
    body = api.get(reverse("staff-integrations-status")).json()
    values = {item["key"]: item.get("value") for item in body["payments"]["fields"]}
    assert values["WALLET_PLAYER_TRANSFER_ENABLED"] is False
    assert values["WALLET_CUSTOM_AMOUNT_MAX_COINS"] == 500


@pytest.mark.django_db
def test_meta_capi_token_is_secret_and_probe_requires_pixel(api, superuser, hosts, settings):
    settings.VITE_META_PIXEL_ID = ""
    api.force_authenticate(superuser)
    endpoint = reverse("staff-integrations-section", kwargs={"section": "analytics"})
    response = api.patch(
        endpoint,
        {"META_CAPI_ACCESS_TOKEN": "EAAB-capi-secret", "META_CAPI_TEST_EVENT_CODE": "TEST123"},
        format="json",
    )
    assert response.status_code == 200, response.content
    assert settings.META_CAPI_ACCESS_TOKEN == "EAAB-capi-secret"
    assert settings.META_CAPI_TEST_EVENT_CODE == "TEST123"
    body = api.get(reverse("staff-integrations-status")).json()
    assert "EAAB-capi-secret" not in str(body)
    token = next(f for f in body["analytics"]["fields"] if f["key"] == "META_CAPI_ACCESS_TOKEN")
    assert token["configured"] is True
    assert token.get("value") in (None, "")
    assert "EAAB-capi-secret" not in str(APIClient().get("/api/v1/public/server/info/").json())

    probe = api.post(reverse("staff-integrations-test", kwargs={"section": "analytics"}), {}, format="json")
    assert probe.json()["ok"] is False
    assert probe.json()["details"]["meta_capi_token_configured"] is True

    api.patch(endpoint, {"VITE_META_PIXEL_ID": "12345abc"}, format="json")
    probe = api.post(reverse("staff-integrations-test", kwargs={"section": "analytics"}), {}, format="json")
    assert probe.json()["ok"] is False

    api.patch(endpoint, {"VITE_META_PIXEL_ID": "123456789012345"}, format="json")
    probe = api.post(reverse("staff-integrations-test", kwargs={"section": "analytics"}), {}, format="json")
    assert probe.json()["ok"] is True
    assert probe.json()["details"]["meta_capi_test_mode"] is True


@pytest.mark.django_db
def test_gtm_accepts_several_containers_and_probe_checks_each(api, superuser, hosts, settings):
    api.force_authenticate(superuser)
    endpoint = reverse("staff-integrations-section", kwargs={"section": "analytics"})
    probe_url = reverse("staff-integrations-test", kwargs={"section": "analytics"})

    api.patch(endpoint, {"VITE_GTM_ID": "GTM-OURS1,GTM-AGENCY1"}, format="json")
    assert settings.VITE_GTM_ID == "GTM-OURS1,GTM-AGENCY1"
    assert APIClient().get("/api/v1/public/server/info/").json()["gtm_id"] == "GTM-OURS1,GTM-AGENCY1"
    probe = api.post(probe_url, {}, format="json").json()
    assert probe["ok"] is True
    assert probe["details"]["gtm_count"] == 2

    api.patch(endpoint, {"VITE_GTM_ID": "GTM-OURS1,G-WRONG"}, format="json")
    assert api.post(probe_url, {}, format="json").json()["ok"] is False


@pytest.mark.django_db
def test_meta_probe_accepts_several_pixels_and_checks_token_pairing(api, superuser, hosts, settings):
    api.force_authenticate(superuser)
    endpoint = reverse("staff-integrations-section", kwargs={"section": "analytics"})
    probe_url = reverse("staff-integrations-test", kwargs={"section": "analytics"})
    api.patch(
        endpoint,
        {"VITE_META_PIXEL_ID": "111111111111111, 222222222222222", "META_CAPI_ACCESS_TOKEN": "tok-a,tok-b,tok-c"},
        format="json",
    )
    probe = api.post(probe_url, {}, format="json").json()
    assert probe["ok"] is False
    assert probe["details"]["meta_pixel_count"] == 2
    assert probe["details"]["meta_capi_token_count"] == 3

    api.patch(endpoint, {"META_CAPI_ACCESS_TOKEN": "tok-shared"}, format="json")
    probe = api.post(probe_url, {}, format="json").json()
    assert probe["ok"] is True


@pytest.mark.django_db
def test_analytics_probe_accepts_several_ga4_and_tiktok_ids(api, superuser, hosts, settings):
    api.force_authenticate(superuser)
    endpoint = reverse("staff-integrations-section", kwargs={"section": "analytics"})
    probe_url = reverse("staff-integrations-test", kwargs={"section": "analytics"})
    api.patch(endpoint, {"VITE_GTAG_ID": "G-AAAA1111,G-BBBB2222", "VITE_TIKTOK_PIXEL_ID": "CAAAA,CBBBB"}, format="json")
    probe = api.post(probe_url, {}, format="json").json()
    assert probe["ok"] is True
    assert probe["details"]["gtag_count"] == 2
    assert probe["details"]["tiktok_pixel_count"] == 2

    api.patch(endpoint, {"VITE_GTAG_ID": "G-AAAA1111,UA-123"}, format="json")
    probe = api.post(probe_url, {}, format="json").json()
    assert probe["ok"] is False
    assert "G-" in probe["message"]


def _meta_token_status(api):
    body = api.get(reverse("staff-integrations-status")).json()
    return next(f for f in body["analytics"]["fields"] if f["key"] == "META_CAPI_ACCESS_TOKEN"), str(body)


@pytest.mark.django_db
def test_meta_token_per_pixel_from_the_list_without_commas(api, superuser, hosts, settings):
    api.force_authenticate(superuser)
    endpoint = reverse("staff-integrations-section", kwargs={"section": "analytics"})
    response = api.patch(
        endpoint,
        {
            "VITE_META_PIXEL_ID": "111111111111111,222222222222222",
            "META_CAPI_PIXEL_TOKENS": {"111111111111111": "tok-a", "222222222222222": "tok-b"},
        },
        format="json",
    )
    assert response.status_code == 200, response.content
    assert settings.META_CAPI_ACCESS_TOKEN == "tok-a,tok-b"
    field, raw = _meta_token_status(api)
    assert "tok-a" not in raw and "tok-b" not in raw
    assert [(i["pixel_id"], i["configured"], i["shared"]) for i in field["items"]] == [
        ("111111111111111", True, False),
        ("222222222222222", True, False),
    ]

    # Reordenar ou remover um pixel mantém o token de cada um.
    api.patch(endpoint, {"VITE_META_PIXEL_ID": "222222222222222,111111111111111"}, format="json")
    assert settings.META_CAPI_ACCESS_TOKEN == "tok-b,tok-a"
    api.patch(endpoint, {"VITE_META_PIXEL_ID": "222222222222222"}, format="json")
    assert settings.META_CAPI_ACCESS_TOKEN == "tok-b"
    # Com um pixel só, o token aparece como do pixel, não como "token para todos".
    field, _raw = _meta_token_status(api)
    assert [(i["pixel_id"], i["configured"], i["shared"]) for i in field["items"]] == [
        ("222222222222222", True, False),
    ]

    # Com tokens por pixel, um pixel novo sem token é recusado e nada muda.
    api.patch(endpoint, {"VITE_META_PIXEL_ID": "222222222222222,111111111111111", "META_CAPI_PIXEL_TOKENS": {"111111111111111": "tok-a"}}, format="json")
    assert settings.META_CAPI_ACCESS_TOKEN == "tok-b,tok-a"
    response = api.patch(endpoint, {"VITE_META_PIXEL_ID": "222222222222222,111111111111111,333333333333333"}, format="json")
    assert response.status_code == 400
    assert "333333333333333" in str(response.json())
    assert settings.VITE_META_PIXEL_ID == "222222222222222,111111111111111"

    # Limpar o token de um pixel quando os outros têm token também é recusado.
    response = api.patch(endpoint, {"META_CAPI_PIXEL_TOKENS": {"111111111111111": "__CLEAR__"}}, format="json")
    assert response.status_code == 400
    assert settings.META_CAPI_ACCESS_TOKEN == "tok-b,tok-a"


@pytest.mark.django_db
def test_meta_shared_token_keeps_working_and_can_be_overridden_per_pixel(api, superuser, hosts, settings):
    api.force_authenticate(superuser)
    endpoint = reverse("staff-integrations-section", kwargs={"section": "analytics"})
    api.patch(endpoint, {"VITE_META_PIXEL_ID": "111111111111111,222222222222222", "META_CAPI_ACCESS_TOKEN": "tok-shared"}, format="json")
    assert settings.META_CAPI_ACCESS_TOKEN == "tok-shared"

    # Pixel novo herda o token compartilhado.
    api.patch(endpoint, {"VITE_META_PIXEL_ID": "111111111111111,222222222222222,333333333333333"}, format="json")
    assert settings.META_CAPI_ACCESS_TOKEN == "tok-shared"
    field, _raw = _meta_token_status(api)
    assert all(item["configured"] and item["shared"] for item in field["items"])
    assert len({item["fingerprint"] for item in field["items"]}) == 1

    # Trocar o token de um pixel guarda a lista na ordem dos pixels.
    api.patch(endpoint, {"META_CAPI_PIXEL_TOKENS": {"222222222222222": "tok-own"}}, format="json")
    assert settings.META_CAPI_ACCESS_TOKEN == "tok-shared,tok-own,tok-shared"
    probe = api.post(reverse("staff-integrations-test", kwargs={"section": "analytics"}), {}, format="json").json()
    assert probe["ok"] is True

    # Um token para todos substitui os tokens por pixel.
    api.patch(endpoint, {"META_CAPI_ACCESS_TOKEN": "tok-new"}, format="json")
    assert settings.META_CAPI_ACCESS_TOKEN == "tok-new"

    response = api.patch(endpoint, {"META_CAPI_PIXEL_TOKENS": {"111111111111111": "a,b"}}, format="json")
    assert response.status_code == 400
    response = api.patch(endpoint, {"META_CAPI_PIXEL_TOKENS": ["tok"]}, format="json")
    assert response.status_code == 400
    assert settings.META_CAPI_ACCESS_TOKEN == "tok-new"

    # Outras seções não aceitam a chave virtual.
    response = api.patch(reverse("staff-integrations-section", kwargs={"section": "smtp"}), {"META_CAPI_PIXEL_TOKENS": {}}, format="json")
    assert response.status_code == 400
