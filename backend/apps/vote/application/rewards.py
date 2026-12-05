"""Validação das recompensas de voto: formato dos jogos com ``chance`` opcional por linha."""

from __future__ import annotations

from apps.games.application.rewards import validate_rewards
from apps.games.domain.exceptions import InvalidRewardError
from apps.vote.domain.exceptions import InvalidVoteConfigError

MAX_REWARDS = 30


def validate_vote_rewards(rewards, *, allow_empty: bool = True) -> list[dict]:
    """Valida a lista e devolve linhas limpas com ``chance`` entre 1 e 100.

    Reutiliza ``validate_rewards`` dos jogos para tipo, quantidade, item e encantamento; a
    chance é a única chave própria do vote. Lança ``InvalidVoteConfigError`` com a mensagem do
    jogo quando uma linha é inválida.
    """

    if rewards in (None, ""):
        rewards = []
    if not isinstance(rewards, list) or len(rewards) > MAX_REWARDS:
        raise InvalidVoteConfigError("Informe até 30 recompensas.")
    if not rewards:
        if allow_empty:
            return []
        raise InvalidVoteConfigError("Informe ao menos uma recompensa.")
    cleaned = []
    for reward in rewards:
        if not isinstance(reward, dict):
            raise InvalidVoteConfigError("Tipo de recompensa inválido.")
        try:
            chance = int(reward.get("chance", 100) if reward.get("chance") not in (None, "") else 100)
        except (TypeError, ValueError):
            raise InvalidVoteConfigError("A chance deve ficar entre 1 e 100.") from None
        if not 1 <= chance <= 100:
            raise InvalidVoteConfigError("A chance deve ficar entre 1 e 100.")
        base = {key: value for key, value in reward.items() if key != "chance"}
        try:
            entry = validate_rewards([base])[0]
        except InvalidRewardError as exc:
            raise InvalidVoteConfigError(exc.message) from None
        entry["chance"] = chance
        cleaned.append(entry)
    return cleaned
