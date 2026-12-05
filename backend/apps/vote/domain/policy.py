"""Regras puras do vote reward: intervalo, sorteio por chance e combo de topsites.

Sem Django. Os tempos chegam como ``datetime`` com fuso; o chamador fornece ``now`` e o
gerador aleatório, o que mantém as regras determinísticas nos testes.
"""

from __future__ import annotations

import random
from collections.abc import Iterable, Sequence
from datetime import datetime, timedelta

MIN_COOLDOWN_HOURS = 1
MAX_COOLDOWN_HOURS = 168
DELIVERY_BAG = "bag"
DELIVERY_CHARACTER = "character"
DELIVERY_MODES = (DELIVERY_BAG, DELIVERY_CHARACTER)


def next_vote_at(last_claim: datetime | None, cooldown_hours: int) -> datetime | None:
    """Momento em que o próximo resgate fica liberado; ``None`` quando nunca votou."""

    if last_claim is None:
        return None
    return last_claim + timedelta(hours=cooldown_hours)


def is_on_cooldown(last_claim: datetime | None, cooldown_hours: int, now: datetime) -> bool:
    """Indica se o último resgate ainda está dentro do intervalo do topsite."""

    release = next_vote_at(last_claim, cooldown_hours)
    return release is not None and release > now


def roll_rewards(rewards: Sequence[dict], rng: random.Random | None = None) -> list[dict]:
    """Sorteia cada recompensa pela própria ``chance`` (1–100, padrão 100).

    Devolve as recompensas obtidas sem a chave ``chance``, prontas para a concessão.
    """

    rng = rng or random.SystemRandom()
    won = []
    for reward in rewards:
        chance = int(reward.get("chance", 100) or 100)
        if chance >= 100 or rng.randint(1, 100) <= chance:
            won.append({key: value for key, value in reward.items() if key != "chance"})
    return won


def combo_completed(
    active_site_ids: Iterable[str],
    claims_since: Iterable[str],
) -> bool:
    """Combo é atingido quando todos os topsites ativos têm resgate na janela."""

    active = {str(site) for site in active_site_ids}
    return bool(active) and active <= {str(site) for site in claims_since}


def month_start(now: datetime) -> datetime:
    """Primeiro instante do mês de ``now`` no mesmo fuso, usado no ranking mensal."""

    return now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
