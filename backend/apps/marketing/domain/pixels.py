"""Leitura da lista de pixels e tokens da Meta (vários pixels recebendo os mesmos eventos)."""

from __future__ import annotations

import re

from apps.marketing.domain.entities import MetaPixel

_SEPARATORS = re.compile(r"[\s,;]+")
_PIXEL_ID = re.compile(r"^\d{5,20}$")


def split_values(raw: str) -> list[str]:
    """Separa por vírgula, ponto e vírgula, espaço ou quebra de linha, sem repetir valores."""

    seen: list[str] = []
    for item in _SEPARATORS.split(raw or ""):
        item = item.strip()
        if item and item not in seen:
            seen.append(item)
    return seen


def parse_pixel_ids(raw: str) -> list[str]:
    """IDs de pixel na ordem informada; valores não numéricos são descartados."""

    return [item for item in split_values(raw) if _PIXEL_ID.match(item)]


def pair_pixels(pixel_ids_raw: str, tokens_raw: str) -> tuple[tuple[MetaPixel, ...], str]:
    """Associa cada pixel ao seu token.

    Um único token vale para todos os pixels (token de usuário do sistema com acesso a todos).
    Vários tokens são pareados pela posição e precisam existir em mesmo número que os pixels.
    Devolve os pares e uma mensagem de erro em português (vazia quando está tudo certo).
    """

    ids = parse_pixel_ids(pixel_ids_raw)
    tokens = split_values(tokens_raw)
    if not ids or not tokens:
        return (), ""
    if len(tokens) == 1:
        return tuple(MetaPixel(pixel_id, tokens[0]) for pixel_id in ids), ""
    if len(tokens) != len(ids):
        return (), "tokens_mismatch"
    return tuple(MetaPixel(pixel_id, token) for pixel_id, token in zip(ids, tokens, strict=True)), ""
