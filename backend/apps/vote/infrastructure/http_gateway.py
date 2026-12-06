from __future__ import annotations

from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from apps.vote.domain.entities import HttpResult
from apps.vote.domain.repositories import IVoteCheckGateway

MAX_BODY_BYTES = 64 * 1024
# Alguns topsites (ex.: L2JBrasil) recusam clientes sem User-Agent de navegador/ferramenta.
USER_AGENT = "Mozilla/5.0 (compatible; PDL-VoteReward/1.0)"


class UrllibVoteCheckGateway(IVoteCheckGateway):
    """Faz GET nos topsites com a biblioteca padrão.

    Aceita só http/https, lê no máximo 64 KB e devolve o status mesmo em 4xx/5xx. Falhas de
    rede viram ``ConnectionError``; o tempo limite vem da configuração do vote.
    """

    def fetch(self, url: str, *, timeout: int, headers: dict[str, str] | None = None) -> HttpResult:
        if not url.lower().startswith(("http://", "https://")):
            raise ConnectionError("unsupported scheme")
        request = Request(
            url,
            headers={"User-Agent": USER_AGENT, "Accept": "application/json, text/plain, */*", **(headers or {})},
        )
        try:
            with urlopen(request, timeout=timeout) as response:
                raw = response.read(MAX_BODY_BYTES)
                status = response.status
                charset = response.headers.get_content_charset() or "utf-8"
        except HTTPError as exc:
            raw = exc.read(MAX_BODY_BYTES) if exc.fp else b""
            status = exc.code
            charset = "utf-8"
        except (URLError, TimeoutError, OSError) as exc:
            raise ConnectionError(str(exc)) from exc
        return HttpResult(status=status, body=raw.decode(charset, errors="replace"))
