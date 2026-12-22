from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
from uuid import UUID


@dataclass(frozen=True, slots=True)
class PaymentOrderEntity:
    """Estado do pedido de pagamento, separando valor monetário, moedas e dados de checkout.

    É um objeto de dados; não carrega métodos de persistência do ORM. Consulte os campos tipados
    abaixo ao montar ou consumir o resultado.
    """

    id: UUID
    user_id: UUID
    amount: Decimal
    coins: Decimal
    currency: str
    package_code: str
    method: str
    status: str
    external_id: str
    checkout_url: str
    client_secret: str
    bonus_applied: Decimal
    total_credited: Decimal
    gateway_data: dict = field(default_factory=dict)
    created_at: datetime | None = None
    paid_at: datetime | None = None
    refunded_amount: Decimal = Decimal(0)
    coins_reversed: Decimal = Decimal(0)
    bonus_reversed: Decimal = Decimal(0)
    reversal_shortfall: Decimal = Decimal(0)
    review_status: str = ""


@dataclass(frozen=True, slots=True)
class CheckoutSession:
    """Referências retornadas pelo provedor ao preparar o checkout de um pedido.

    É um objeto de dados; não carrega métodos de persistência do ORM. Consulte os campos tipados
    abaixo ao montar ou consumir o resultado.
    """

    external_id: str
    checkout_url: str
    client_secret: str = ""
    public_key: str = ""


@dataclass(frozen=True, slots=True)
class ProcessResult:
    """Resultado normalizado do provedor, com status e dados de pagamento/PIX/boleto quando
    disponíveis.

    É um objeto de dados; não carrega métodos de persistência do ORM. Consulte os campos tipados
    abaixo ao montar ou consumir o resultado.
    """

    status: str
    external_id: str = ""
    pix_qr_code: str = ""
    pix_qr_code_base64: str = ""
    pix_ticket_url: str = ""
    boleto_url: str = ""
    boleto_barcode: str = ""
    message: str = ""
    raw: dict = field(default_factory=dict)
    # Total já devolvido ao pagador (estorno parcial ou total), na moeda do pedido.
    refunded_amount: Decimal = Decimal(0)


#: Resultados do provedor que indicam dinheiro devolvido ou contestado; nunca liquidam pedidos.
REVERSAL_STATUSES = frozenset({"refunded", "charged_back", "disputed"})


def payment_method_from_raw(raw: dict | None) -> str:
    """Meio de pagamento efetivo informado pelo provedor, para as regras de bônus.

    Devolve ``"pix"`` quando o pagamento do Mercado Pago foi PIX (``payment_method_id`` ``pix``
    ou ``payment_type_id`` ``bank_transfer``/``pix``, a mesma regra do gateway) e ``""`` nos
    demais casos. Não consulta o provedor: lê só o dicionário já obtido.
    """

    if not isinstance(raw, dict):
        return ""
    method_id = str(raw.get("payment_method_id") or "").lower()
    type_id = str(raw.get("payment_type_id") or "").lower()
    if method_id == "pix" or type_id in {"bank_transfer", "pix"}:
        return "pix"
    return ""


@dataclass(frozen=True, slots=True)
class PaymentAttemptEntity:
    """Tentativa lógica de cobrança: chave de idempotência, referência externa e estado.

    É um objeto de dados; não carrega métodos de persistência do ORM.
    """

    id: UUID
    order_id: UUID
    number: int
    idempotency_key: UUID
    external_id: str
    status: str
