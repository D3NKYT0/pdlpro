from datetime import timedelta
from decimal import Decimal

import pytest
from django.contrib.auth import get_user_model
from django.utils import timezone
from rest_framework.test import APIClient

from apps.payment.tests.helpers import confirm_mock_payment
from apps.wallet.infrastructure.bonus import DjangoPurchaseBonusPolicy
from apps.wallet.infrastructure.models import CoinPurchaseBonus, CoinPurchasePromo

User = get_user_model()


@pytest.fixture
def api():
    return APIClient()


@pytest.fixture
def player(db):
    return User.objects.create_user(username="payer", email="payer@pdl.dev", password="Secret123")


@pytest.mark.django_db
def test_create_and_confirm_payment_credits_wallet_and_bonus(api, player):
    CoinPurchaseBonus.objects.create(
        min_amount=Decimal("10.00"),
        percent=Decimal("10.00"),
        description="Bônus 10%",
        active=True,
    )
    api.force_authenticate(user=player)
    created = api.post("/api/v1/customer/payments/", {"amount": "50.00", "method": "mock"}, format="json")
    assert created.status_code == 200, created.data
    order_id = created.data["id"]
    blocked = api.post(f"/api/v1/customer/payments/{order_id}/confirm/", format="json")
    assert blocked.status_code == 403, blocked.data
    confirmed = confirm_mock_payment(order_id)
    assert confirmed.status_code == 200, confirmed.data
    assert confirmed.data["status"] == "confirmed"
    assert confirmed.data["bonus_applied"] == "5.00"
    wallet = api.get("/api/v1/shared/wallet/")
    assert wallet.status_code == 200
    assert wallet.data["balance"] == "50.00"
    assert wallet.data["bonus_balance"] == "5.00"


@pytest.mark.django_db
def test_payment_catalog_and_package_credits_coins(api, player):
    from apps.wallet.infrastructure.models import CoinPackage

    pack = CoinPackage.objects.create(
        code="test_plus",
        name="Plus",
        coins=Decimal("120.00"),
        price_brl=Decimal("100.00"),
        price_usd=Decimal("18.90"),
        active=True,
    )
    api.force_authenticate(user=player)
    catalog = api.get("/api/v1/customer/payments/catalog/")
    assert catalog.status_code == 200
    assert catalog.data["promo"] is None
    assert any(row["code"] == "test_plus" for row in catalog.data["packages"])
    assert any(method["id"] == "mock" for method in catalog.data["methods"])
    created = api.post(
        "/api/v1/customer/payments/",
        {"package_id": str(pack.id), "currency": "BRL", "method": "mock"},
        format="json",
    )
    assert created.status_code == 200, created.data
    assert created.data["coins"] == "120.00"
    assert created.data["amount"] == "100.00"
    confirmed = confirm_mock_payment(created.data["id"])
    assert confirmed.status_code == 200
    wallet = api.get("/api/v1/shared/wallet/")
    assert wallet.data["balance"] == "120.00"


@pytest.mark.django_db
def test_payment_catalog_exposes_active_promo(api, player):
    CoinPurchasePromo.objects.create(
        percent=Decimal("15.00"),
        title="Recarga em promoção",
        description="15% a mais de moedas",
        active=True,
    )
    api.force_authenticate(user=player)
    catalog = api.get("/api/v1/customer/payments/catalog/")
    assert catalog.status_code == 200
    assert catalog.data["promo"] == {
        "percent": "15.00",
        "title": "Recarga em promoção",
        "description": "15% a mais de moedas",
    }


@pytest.mark.django_db
def test_payment_catalog_hides_expired_promo(api, player):
    CoinPurchasePromo.objects.create(
        percent=Decimal("15.00"),
        title="Expirada",
        description="Já passou",
        active=True,
        ends_at=timezone.now() - timedelta(hours=1),
    )
    api.force_authenticate(user=player)
    catalog = api.get("/api/v1/customer/payments/catalog/")
    assert catalog.status_code == 200
    assert catalog.data["promo"] is None


@pytest.mark.django_db
def test_confirm_payment_applies_promo_bonus_without_tier(api, player):
    CoinPurchasePromo.objects.create(
        percent=Decimal("20.00"),
        title="Campanha 20%",
        description="Bônus promo 20%",
        active=True,
    )
    api.force_authenticate(user=player)
    created = api.post("/api/v1/customer/payments/", {"amount": "50.00", "method": "mock"}, format="json")
    assert created.status_code == 200, created.data
    confirmed = confirm_mock_payment(created.data["id"])
    assert confirmed.status_code == 200, confirmed.data
    assert confirmed.data["bonus_applied"] == "10.00"
    wallet = api.get("/api/v1/shared/wallet/")
    assert wallet.data["balance"] == "50.00"
    assert wallet.data["bonus_balance"] == "10.00"


@pytest.mark.django_db
def test_bonus_policy_uses_max_of_tier_and_promo():
    CoinPurchaseBonus.objects.create(
        min_amount=Decimal("10.00"),
        percent=Decimal("10.00"),
        description="Faixa 10%",
        active=True,
    )
    CoinPurchasePromo.objects.create(
        percent=Decimal("25.00"),
        title="Campanha",
        description="Promo 25%",
        active=True,
    )
    preview = DjangoPurchaseBonusPolicy().preview(Decimal("50.00"))
    assert preview.percent == Decimal("25.00")
    assert preview.bonus == Decimal("12.00")
    assert preview.description == "Promo 25%"

    CoinPurchasePromo.objects.all().update(active=False)
    CoinPurchasePromo.objects.create(
        percent=Decimal("10.00"),
        title="Campanha menor",
        description="Promo 10%",
        active=True,
    )
    CoinPurchaseBonus.objects.all().delete()
    CoinPurchaseBonus.objects.create(
        min_amount=Decimal("10.00"),
        percent=Decimal("30.00"),
        description="Faixa 30%",
        active=True,
    )
    preview = DjangoPurchaseBonusPolicy().preview(Decimal("50.00"))
    assert preview.percent == Decimal("30.00")
    assert preview.bonus == Decimal("15.00")
    assert preview.description == "Faixa 30%"


@pytest.mark.django_db
def test_usd_custom_amount_converts_to_coins(api, player):
    api.force_authenticate(user=player)
    created = api.post(
        "/api/v1/customer/payments/",
        {"amount": "10.00", "currency": "USD", "method": "mock"},
        format="json",
    )
    assert created.status_code == 200, created.data
    assert created.data["currency"] == "USD"
    assert created.data["coins"] == "50.00"
    confirmed = confirm_mock_payment(created.data["id"])
    assert confirmed.status_code == 200
    wallet = api.get("/api/v1/shared/wallet/")
    assert wallet.data["balance"] == "50.00"


@pytest.mark.django_db
def test_payment_orders_list_is_paginated(api, player):
    from apps.payment.infrastructure.models import PedidoPagamento

    for index in range(3):
        PedidoPagamento.objects.create(
            user=player,
            amount=Decimal("10.00") + index,
            coins=Decimal("10.00") + index,
            currency="BRL",
            method="mock",
            status="pending",
        )
    api.force_authenticate(user=player)
    response = api.get("/api/v1/customer/payments/", {"page_size": 2})
    assert response.status_code == 200
    assert response.data["count"] == 3
    assert response.data["total_pages"] == 2
    assert len(response.data["results"]) == 2
    assert "created_at" in response.data["results"][0]
    page_two = api.get("/api/v1/customer/payments/", {"page": 2, "page_size": 2})
    assert page_two.status_code == 200
    assert len(page_two.data["results"]) == 1


@pytest.mark.django_db
def test_real_methods_cannot_be_confirmed_manually(api, player):
    from apps.payment.infrastructure.models import PedidoPagamento

    order = PedidoPagamento.objects.create(
        user=player,
        amount=Decimal("9.90"),
        coins=Decimal("50.00"),
        currency="USD",
        method="stripe",
        status="pending",
    )
    api.force_authenticate(user=player)
    response = api.post(f"/api/v1/customer/payments/{order.id}/confirm/")
    assert response.status_code == 403
    staff_response = confirm_mock_payment(order.id)
    assert staff_response.status_code == 400


@pytest.mark.django_db
def test_confirm_payment_publishes_extension_hook(api, player):
    from common.di.bootstrap import DependencyInjection
    from common.hooks import HookEvent, HookNames, IHookBus, IHookHandler

    class Recorder(IHookHandler):
        names = frozenset({HookNames.PAYMENT_SETTLED})

        def __init__(self) -> None:
            self.events: list[HookEvent] = []

        def handle(self, event: HookEvent) -> None:
            self.events.append(event)

    recorder = Recorder()
    DependencyInjection.root().resolve(IHookBus).add(recorder)
    api.force_authenticate(user=player)
    created = api.post("/api/v1/customer/payments/", {"amount": "10.00", "method": "mock"}, format="json")
    assert created.status_code == 200, created.data
    confirmed = confirm_mock_payment(created.data["id"])
    assert confirmed.status_code == 200, confirmed.data
    assert recorder.events
    assert recorder.events[0].payload["order_id"] == created.data["id"]
    assert recorder.events[0].payload["user_id"] == str(player.id)
    replay = confirm_mock_payment(created.data["id"])
    assert replay.status_code == 200
    assert len(recorder.events) == 1


def _catalog_queries(api, count):
    from django.db import connection
    from django.test.utils import CaptureQueriesContext

    from apps.wallet.infrastructure.models import CoinPackage, CoinPackagePrice

    for index in range(count):
        pack = CoinPackage.objects.create(
            code=f"bulk_{count}_{index}",
            name=f"Pacote {index}",
            coins=Decimal(50 * (index + 1)),
            price_brl=Decimal(10 * (index + 1)),
            price_usd=Decimal(2 * (index + 1)),
            active=True,
        )
        CoinPackagePrice.objects.update_or_create(
            package=pack, currency_code="BRL", defaults={"amount": Decimal(10 * (index + 1))}
        )
    with CaptureQueriesContext(connection) as captured:
        response = api.get("/api/v1/customer/payments/catalog/")
    assert response.status_code == 200
    assert len(response.data["packages"]) == count
    return len(captured.captured_queries), response.data["packages"]


@pytest.mark.django_db
def test_payment_catalog_query_count_does_not_grow_with_packages(api, player):
    from apps.wallet.infrastructure.models import CoinPackage

    CoinPackage.objects.all().delete()
    CoinPurchaseBonus.objects.all().delete()
    CoinPurchaseBonus.objects.create(min_amount=Decimal("100.00"), percent=Decimal("10.00"), description="Faixa", active=True)
    api.force_authenticate(user=player)
    one, _ = _catalog_queries(api, 1)
    CoinPackage.objects.all().delete()
    many, packages = _catalog_queries(api, 6)

    assert many == one
    # A vitrine continua aplicando a faixa certa a cada pacote.
    bonuses = {row["coins"]: row["bonus"] for row in packages}
    assert bonuses["50.00"] == "0.00"
    assert bonuses["100.00"] == "10.00"
    assert bonuses["300.00"] == "30.00"


def test_bonus_preview_many_matches_preview(db):
    CoinPurchaseBonus.objects.all().delete()
    CoinPurchaseBonus.objects.create(
        min_amount=Decimal("10.00"), max_amount=Decimal("99.00"), percent=Decimal("5.00"), description="A", active=True
    )
    CoinPurchaseBonus.objects.create(min_amount=Decimal("100.00"), percent=Decimal("15.00"), description="B", active=True)
    CoinPurchaseBonus.objects.create(min_amount=Decimal("0.00"), percent=Decimal("50.00"), description="off", active=False)
    CoinPurchasePromo.objects.create(percent=Decimal("8.00"), title="Promo", active=True)
    policy = DjangoPurchaseBonusPolicy()
    amounts = [Decimal("5.00"), Decimal("10.00"), Decimal("99.00"), Decimal("100.00"), Decimal("1000.00")]

    assert policy.preview_many(amounts) == [policy.preview(amount) for amount in amounts]
