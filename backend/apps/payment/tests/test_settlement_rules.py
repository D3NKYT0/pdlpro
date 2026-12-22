"""Liquidação após cancelamento local e bônus de PIX/1ª recarga iguais ao simulador da equipe.

Somente o SDK do Mercado Pago é simulado; pedidos, carteira e campanha usam o ORM real.
"""

from decimal import Decimal

import pytest
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient

from apps.payment.application.use_cases import (
    ApplyGatewayPaymentInput,
    ApplyGatewayPaymentUseCase,
)
from apps.payment.application.webhooks import (
    HandleMercadoPagoWebhookInput,
    HandleMercadoPagoWebhookUseCase,
)
from apps.payment.domain.entities import payment_method_from_raw
from apps.payment.domain.exceptions import PaymentNotPendingError
from apps.payment.infrastructure.models import PedidoPagamento
from apps.wallet.infrastructure.models import (
    CoinPurchasePromo,
    Wallet,
    WalletTransaction,
)
from common.di.bootstrap import DependencyInjection

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def mercadopago(settings):
    settings.PAYMENT_METHODS = ["mercadopago"]
    settings.MERCADO_PAGO_ACTIVATE_PAYMENTS = True
    settings.MERCADO_PAGO_ACCESS_TOKEN = "mp-token"
    settings.MERCADO_PAGO_PUBLIC_KEY = "mp-pk"


@pytest.fixture
def owner():
    return get_user_model().objects.create_user(username="settle-rules", email="settle-rules@test.dev")


@pytest.fixture
def api(owner):
    client = APIClient()
    client.force_authenticate(owner)
    return client


def _order(owner, *, status="processing", external_id="mp-1", method="mercadopago", coins=100):
    return PedidoPagamento.objects.create(
        user=owner,
        amount=coins,
        coins=coins,
        currency="BRL",
        method=method,
        status=status,
        external_id=external_id,
    )


def _apply(**kwargs):
    use_case = DependencyInjection.root().create_scope().resolve(ApplyGatewayPaymentUseCase)
    return use_case.execute(ApplyGatewayPaymentInput(approved=True, **kwargs))


def _campaign(**overrides):
    values = {
        "percent": Decimal("0.00"),
        "title": "Campanha de teste",
        "pix_bonus_percent": Decimal("10.00"),
        "first_purchase_active": True,
        "first_purchase_percent": Decimal("20.00"),
    }
    values.update(overrides)
    return CoinPurchasePromo.objects.create(**values)


def _balances(owner):
    wallet = Wallet.objects.get(user=owner)
    return wallet.balance, wallet.bonus_balance


# --- Cancelamento local seguido de aprovação do provedor -----------------------------------


def test_approval_after_player_cancel_credits_once(api, owner):
    order = _order(owner)
    assert api.post(f"/api/v1/customer/payments/{order.id}/cancel/").status_code == 200
    order.refresh_from_db()
    assert order.status == "cancelled"

    for _ in range(2):
        _apply(external_id="mp-1", order_id=order.id)

    order.refresh_from_db()
    assert order.status == "confirmed"
    assert _balances(owner)[0] == Decimal("100.00")
    assert WalletTransaction.objects.filter(wallet__user=owner).count() == 1


def test_cancelled_order_is_not_settled_by_an_unrelated_reference(owner):
    order = _order(owner, status="cancelled", external_id="mp-mine")

    assert _apply(external_id="mp-foreign", order_id=order.id) is None

    order.refresh_from_db()
    assert order.status == "cancelled"
    assert not WalletTransaction.objects.exists()


def test_cancelled_order_without_provider_reference_is_not_settled(owner):
    order = _order(owner, status="cancelled", external_id="")

    with pytest.raises(PaymentNotPendingError):
        _apply(external_id="", order_id=order.id)

    order.refresh_from_db()
    assert order.status == "cancelled"
    assert not WalletTransaction.objects.exists()


# --- Bônus de PIX e de primeira recarga ------------------------------------------------------


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ({"payment_method_id": "pix", "payment_type_id": "bank_transfer"}, "pix"),
        ({"payment_type_id": "bank_transfer"}, "pix"),
        ({"payment_method_id": "visa", "payment_type_id": "credit_card"}, ""),
        ({}, ""),
        (None, ""),
    ],
)
def test_payment_method_from_raw(raw, expected):
    assert payment_method_from_raw(raw) == expected


def test_first_pix_recharge_gets_pix_and_first_purchase_bonus(owner):
    _campaign()
    order = _order(owner)

    _apply(external_id="mp-1", order_id=order.id, payment_method="pix")

    order.refresh_from_db()
    assert order.bonus_applied == Decimal("30.00")
    assert _balances(owner) == (Decimal("100.00"), Decimal("30.00"))


def test_second_pix_recharge_gets_only_pix_bonus(owner):
    _campaign()
    first = _order(owner, external_id="mp-1")
    second = _order(owner, external_id="mp-2")

    _apply(external_id="mp-1", order_id=first.id, payment_method="pix")
    _apply(external_id="mp-2", order_id=second.id, payment_method="pix")

    second.refresh_from_db()
    assert second.bonus_applied == Decimal("10.00")
    assert _balances(owner) == (Decimal("200.00"), Decimal("40.00"))


def test_first_recharge_by_card_gets_only_first_purchase_bonus(owner):
    _campaign()
    order = _order(owner)

    _apply(external_id="mp-1", order_id=order.id, payment_method="")

    order.refresh_from_db()
    assert order.bonus_applied == Decimal("20.00")


def test_first_purchase_bonus_is_granted_once_across_orders(owner):
    _campaign(pix_bonus_percent=Decimal("0.00"))
    orders = [_order(owner, external_id=f"mp-{index}") for index in range(3)]

    for index, order in enumerate(orders):
        _apply(external_id=f"mp-{index}", order_id=order.id)
        _apply(external_id=f"mp-{index}", order_id=order.id)

    bonuses = sorted(PedidoPagamento.objects.filter(user=owner).values_list("bonus_applied", flat=True))
    assert bonuses == [Decimal("0.00"), Decimal("0.00"), Decimal("20.00")]
    assert _balances(owner) == (Decimal("300.00"), Decimal("20.00"))


def test_staff_simulation_does_not_consume_first_purchase(owner):
    _campaign(pix_bonus_percent=Decimal("0.00"))
    _order(owner, status="confirmed", external_id="", method="mock")
    order = _order(owner)

    _apply(external_id="mp-1", order_id=order.id)

    order.refresh_from_db()
    assert order.bonus_applied == Decimal("20.00")


def test_refunded_purchase_still_counts_as_previous_purchase(owner):
    _campaign(pix_bonus_percent=Decimal("0.00"))
    previous = _order(owner, status="confirmed", external_id="mp-old")
    previous.refunded_amount = previous.amount
    previous.save()
    order = _order(owner)

    _apply(external_id="mp-1", order_id=order.id)

    order.refresh_from_db()
    assert order.bonus_applied == Decimal("0.00")


def test_settlement_matches_staff_simulator(owner, api):
    _campaign()
    User = get_user_model()
    staff = User.objects.create_user(username="settle-staff", email="s@test.dev", is_staff=True, role=User.Role.ADMIN)
    staff_api = APIClient()
    staff_api.force_authenticate(staff)
    simulated = staff_api.post(
        "/api/v1/staff/bonus-simulation/",
        {"amount": "100", "payment_method": "pix", "is_first_purchase": True},
        format="json",
    )
    assert simulated.status_code == 200, simulated.data
    order = _order(owner)

    _apply(external_id="mp-1", order_id=order.id, payment_method="pix")

    order.refresh_from_db()
    assert str(order.bonus_applied) == simulated.data["bonus"]


def test_mercadopago_webhook_passes_pix_to_settlement(owner, mocker):
    _campaign(first_purchase_active=False)
    order = _order(owner)
    sdk = mocker.patch("mercadopago.SDK").return_value
    sdk.payment.return_value.get.return_value = {
        "status": 200,
        "response": {
            "id": "mp-1",
            "status": "approved",
            "payment_method_id": "pix",
            "payment_type_id": "bank_transfer",
            "transaction_amount": 100,
            "metadata": {"order_id": str(order.id)},
        },
    }
    use_case = DependencyInjection.root().create_scope().resolve(HandleMercadoPagoWebhookUseCase)

    use_case.execute(HandleMercadoPagoWebhookInput(payload={"type": "payment", "data": {"id": "mp-1"}}))

    order.refresh_from_db()
    assert order.status == "confirmed"
    assert order.bonus_applied == Decimal("10.00")
