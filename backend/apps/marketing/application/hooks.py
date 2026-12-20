"""Ouvintes dos ganchos do core que viram eventos de servidor na Conversions API.

``payment.settled`` → ``Purchase`` com o valor pago; ``account.linked`` → ``GameAccountCreated``.
Os ``event_id`` são determinísticos para casar com o Pixel do navegador e evitar duplicatas
quando o mesmo gancho é publicado de novo.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from decimal import Decimal, InvalidOperation
from uuid import UUID

from apps.marketing.application.use_cases import (
    TrackServerEventInput,
    TrackServerEventUseCase,
)
from common.hooks import HookEvent, HookNames, IHookHandler

logger = logging.getLogger(__name__)

UseCaseFactory = Callable[[], TrackServerEventUseCase]


def purchase_event_id(order_id: str) -> str:
    """ID compartilhado com ``trackPurchase`` no navegador (``purchase.<pedido>``)."""

    return f"purchase.{order_id}"


def game_account_event_id(user_id: str, login: str) -> str:
    return f"game_account.{user_id}.{login.lower()}"[:100]


class MetaPurchaseHook(IHookHandler):
    """Envia ``Purchase`` quando um pagamento é confirmado (inclusive por webhook, sem a página aberta)."""

    names = frozenset({HookNames.PAYMENT_SETTLED})

    def __init__(self, factory: UseCaseFactory) -> None:
        self._factory = factory

    def handle(self, event: HookEvent) -> None:
        payload = event.payload
        try:
            user_id = UUID(str(payload.get("user_id")))
            amount = Decimal(str(payload.get("amount", "0")))
        except (ValueError, InvalidOperation):
            logger.warning("Gancho %s sem user_id/amount válidos; Purchase ignorado.", event.name)
            return
        order_id = str(payload.get("order_id") or "")
        if not order_id or amount <= 0:
            return
        custom_data = {
            "value": float(round(amount, 2)),
            "currency": str(payload.get("currency") or "BRL").upper(),
            "content_type": "product",
            "order_id": order_id,
        }
        package = str(payload.get("package_code") or "")
        if package:
            custom_data["content_ids"] = [package]
        self._factory().execute(
            TrackServerEventInput(
                user_id=user_id,
                event_name="Purchase",
                event_id=purchase_event_id(order_id),
                custom_data=custom_data,
            )
        )


class MetaGameAccountHook(IHookHandler):
    """Envia ``GameAccountCreated`` quando o jogador cria ou vincula uma conta do jogo."""

    names = frozenset({HookNames.ACCOUNT_LINKED})

    def __init__(self, factory: UseCaseFactory) -> None:
        self._factory = factory

    def handle(self, event: HookEvent) -> None:
        payload = event.payload
        try:
            user_id = UUID(str(payload.get("user_id")))
        except ValueError:
            return
        login = str(payload.get("login") or "")
        if not login:
            return
        self._factory().execute(
            TrackServerEventInput(
                user_id=user_id,
                event_name="GameAccountCreated",
                event_id=game_account_event_id(str(user_id), login),
                custom_data={"content_name": "game_account"},
            )
        )
