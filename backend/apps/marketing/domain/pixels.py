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


def split_tokens(raw: str) -> list[str]:
    """Tokens na ordem informada, sem tirar repetidos: dois pixels podem usar o mesmo token."""

    return [item for item in _SEPARATORS.split(raw or "") if item.strip()]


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
    tokens = split_tokens(tokens_raw)
    if not ids or not tokens:
        return (), ""
    if len(tokens) == 1:
        return tuple(MetaPixel(pixel_id, tokens[0]) for pixel_id in ids), ""
    if len(tokens) != len(ids):
        return (), "tokens_mismatch"
    return tuple(MetaPixel(pixel_id, token) for pixel_id, token in zip(ids, tokens, strict=True)), ""


def tokens_by_pixel(pixel_ids_raw: str, tokens_raw: str) -> dict[str, str]:
    """Token de cada pixel, pela mesma regra de ``pair_pixels`` (vazio quando as quantidades não batem)."""

    ids = parse_pixel_ids(pixel_ids_raw)
    tokens = split_tokens(tokens_raw)
    if not ids or not tokens:
        return {}
    if len(tokens) == 1:
        return dict.fromkeys(ids, tokens[0])
    if len(tokens) != len(ids):
        return {}
    return dict(zip(ids, tokens, strict=True))


def rebuild_capi_tokens(
    old_ids_raw: str,
    old_tokens_raw: str,
    new_ids_raw: str,
    *,
    general: str | None,
    overrides: dict[str, str],
) -> tuple[str | None, list[str]]:
    """Recalcula ``META_CAPI_ACCESS_TOKEN`` quando o admin edita a lista de pixels ou um token por pixel.

    ``general`` é o token novo para todos (``""`` limpa, ``None`` não mexe). ``overrides`` traz o
    token digitado na linha de cada pixel (``""`` limpa aquele pixel). Cada pixel mantém o token
    que já tinha, inclusive quando a lista é reordenada ou perde um pixel; um pixel novo herda o
    token compartilhado. Devolve o valor a gravar (um token só quando todos são iguais, senão a
    lista na ordem dos pixels; ``None`` mantém o valor atual) e os pixels que ficaram sem token.
    """

    new_ids = parse_pixel_ids(new_ids_raw)
    if not new_ids:
        return None, []
    old_map = tokens_by_pixel(old_ids_raw, old_tokens_raw)
    old_tokens = split_tokens(old_tokens_raw)
    shared = old_tokens[0] if len(old_tokens) == 1 else ""
    tokens = {pid: (general if general is not None else old_map.get(pid) or shared) for pid in new_ids}
    for pid, token in overrides.items():
        if pid in tokens:
            tokens[pid] = token
    values = [tokens[pid] for pid in new_ids]
    touched = general is not None or bool(overrides)
    if not any(values):
        return ("" if touched else None), []
    missing = [pid for pid in new_ids if not tokens[pid]]
    if missing:
        return None, missing
    if len(set(values)) == 1:
        return values[0], []
    return ",".join(values), []
