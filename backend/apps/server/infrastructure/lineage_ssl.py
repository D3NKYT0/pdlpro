"""Argumentos SSLAlchemy/PyMySQL para o banco Lineage 2."""

from __future__ import annotations

import logging
import os
import ssl
from typing import Any

from apps.server.domain.exceptions import LineageSslFileMissingError

logger = logging.getLogger(__name__)
_SSL_FILE_KEYS = ("ca", "cert", "key")


def build_lineage_connect_args(
    *,
    ssl_enabled: bool,
    verify: bool = True,
    ca: str = "",
    cert: str = "",
    key: str = "",
) -> dict[str, Any]:
    """Monta ``connect_args`` do SQLAlchemy para TLS opcional no MySQL do jogo.

    ``ssl_enabled=False`` preserva o comportamento atual (sem TLS). Com TLS ligado,
    ``verify=True`` usa o CA informado ou o estoque do sistema; ``verify=False``
    cifra o canal sem validar o certificado (aceitável só em rede isolada).
    """

    if not ssl_enabled:
        return {}
    ssl_ctx: dict[str, Any] = {}
    if ca:
        ssl_ctx["ca"] = ca
    if cert:
        ssl_ctx["cert"] = cert
    if key:
        ssl_ctx["key"] = key
    if verify:
        ssl_ctx["check_hostname"] = True
        ssl_ctx["verify_mode"] = ssl.CERT_REQUIRED
    else:
        ssl_ctx["check_hostname"] = False
        ssl_ctx["verify_mode"] = ssl.CERT_NONE
    return {"ssl": ssl_ctx}


def require_lineage_ssl_files(connect_args: dict[str, Any]) -> dict[str, Any]:
    """Confere se os PEM configurados existem antes de abrir a conexão TLS.

    Sem esta checagem o PyMySQL falha dentro do pool com ``FileNotFoundError`` e a
    requisição vira um 500 genérico. Aqui o caminho ausente vai para o log (com a dica
    do volume Docker) e a borda HTTP recebe ``LineageSslFileMissingError`` (503).
    Devolve ``connect_args`` inalterado quando tudo existe ou o TLS está desligado.
    """

    ssl_ctx = connect_args.get("ssl") or {}
    missing = [
        str(ssl_ctx[name])
        for name in _SSL_FILE_KEYS
        if ssl_ctx.get(name) and not os.path.isfile(str(ssl_ctx[name]))
    ]
    if missing:
        logger.error(
            "TLS do MySQL Lineage: arquivo(s) não encontrado(s): %s. Coloque o PEM em "
            "secrets/lineage-mysql/ na pasta da instalação (montada em "
            "/run/secrets/lineage-mysql) ou corrija LINEAGE_DB_SSL_CA/_CERT/_KEY no .env "
            "ou em Integrações. Guia: docs/integracoes/lineage-mysql-ssl.md",
            ", ".join(missing),
        )
        raise LineageSslFileMissingError(missing)
    return connect_args


def lineage_connect_args_from_settings(django_settings) -> dict[str, Any]:
    """Lê ``LINEAGE_DB_SSL*`` dos settings Django e valida os PEM configurados.

    Levanta ``LineageSslFileMissingError`` quando um caminho de CA/cert/key não existe.
    """

    return require_lineage_ssl_files(build_lineage_connect_args(
        ssl_enabled=bool(getattr(django_settings, "LINEAGE_DB_SSL", False)),
        verify=bool(getattr(django_settings, "LINEAGE_DB_SSL_VERIFY", True)),
        ca=str(getattr(django_settings, "LINEAGE_DB_SSL_CA", "") or ""),
        cert=str(getattr(django_settings, "LINEAGE_DB_SSL_CERT", "") or ""),
        key=str(getattr(django_settings, "LINEAGE_DB_SSL_KEY", "") or ""),
    ))
