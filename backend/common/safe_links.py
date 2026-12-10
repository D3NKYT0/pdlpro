"""Política de destinos para links editáveis pela equipe (banners e similares).

Aceita apenas caminhos internos (``/painel``) e endereços ``https://`` com host.
Rejeita esquemas executáveis (``javascript:``, ``data:``), URLs relativas ao
protocolo (``//host``), barras invertidas e caracteres de controle, que alguns
navegadores normalizam para outro destino. Função pura, sem Django.
"""

from __future__ import annotations

from urllib.parse import urlparse

LINK_POLICY_MESSAGE = "Use um caminho interno (/pagina) ou um endereço https://."


def is_safe_link(value: str | None) -> bool:
    """Indica se ``value`` pode ser usado como destino de navegação; vazio é aceito."""

    text = (value or "").strip()
    if not text:
        return True
    if any(ord(char) < 0x20 or ord(char) == 0x7F or char.isspace() or char == "\\" for char in text):
        return False
    if text.startswith("/"):
        return not text.startswith("//")
    parsed = urlparse(text)
    return parsed.scheme == "https" and bool(parsed.netloc) and not parsed.netloc.startswith("@")
