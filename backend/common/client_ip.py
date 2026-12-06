"""Resolução segura do endereço IP do cliente considerando proxies reversos confiáveis."""

from __future__ import annotations

from functools import lru_cache
from ipaddress import IPv4Network, IPv6Network, ip_address, ip_network
from typing import Any

from django.conf import settings

# Faixas publicadas em https://www.cloudflare.com/ips/ (dez/2026). Um salto da cadeia
# X-Forwarded-For nessas faixas é a borda do Cloudflare, nunca o jogador.
CLOUDFLARE_NETWORKS = (
    "173.245.48.0/20",
    "103.21.244.0/22",
    "103.22.200.0/22",
    "103.31.4.0/22",
    "141.101.64.0/18",
    "108.162.192.0/18",
    "190.93.240.0/20",
    "188.114.96.0/20",
    "197.234.240.0/22",
    "198.41.128.0/17",
    "162.158.0.0/15",
    "104.16.0.0/13",
    "104.24.0.0/14",
    "172.64.0.0/13",
    "131.0.72.0/22",
    "2400:cb00::/32",
    "2606:4700::/32",
    "2803:f800::/32",
    "2405:b500::/32",
    "2405:8100::/32",
    "2a06:98c0::/29",
    "2c0f:f248::/32",
)


# Redes internas por onde passam o Docker e os proxies do host. Não usa ``is_private`` do
# Python, que inclui as faixas de documentação (203.0.113.0/24 etc.).
INTERNAL_NETWORKS = tuple(
    ip_network(cidr)
    for cidr in (
        "10.0.0.0/8",
        "172.16.0.0/12",
        "192.168.0.0/16",
        "127.0.0.0/8",
        "169.254.0.0/16",
        "::1/128",
        "fc00::/7",
        "fe80::/10",
    )
)


def _is_internal(address) -> bool:
    mapped = getattr(address, "ipv4_mapped", None)
    target = mapped or address
    return any(target.version == network.version and target in network for network in INTERNAL_NETWORKS)


@lru_cache(maxsize=8)
def _infrastructure_networks(extra: tuple[str, ...]) -> tuple[IPv4Network | IPv6Network, ...]:
    networks = []
    for cidr in (*CLOUDFLARE_NETWORKS, *extra):
        try:
            networks.append(ip_network(cidr.strip(), strict=False))
        except ValueError:
            continue
    return tuple(networks)


def _parse(value: str):
    try:
        return ip_address(value.strip())
    except ValueError:
        return None


def _is_infrastructure(address) -> bool:
    """Salto que só pode ser proxy: rede interna/Docker, loopback, Cloudflare ou CIDR extra."""

    if _is_internal(address):
        return True
    extra = tuple(getattr(settings, "TRUSTED_PROXY_CIDRS", ()) or ())
    return any(
        address.version == network.version and address in network for network in _infrastructure_networks(extra)
    )


def extract_client_ip(request: Any) -> str | None:
    """Extrai o IP confiável do cliente considerando a cadeia de proxies reversos.

    Previne IP spoofing via cabeçalho forjado X-Forwarded-For pelo cliente: em vez de pegar
    o primeiro IP (controlado pelo atacante), lê o endereço confiável a partir da direita
    conforme TRUSTED_PROXY_COUNT (ou REST_FRAMEWORK['NUM_PROXIES']).

    Quando há mais proxies que o contado (Cloudflare → proxy do host → nginx do painel), o
    salto escolhido cai num IP de infraestrutura. Nesse caso a leitura continua para a
    esquerda enquanto o salto for rede interna, loopback ou Cloudflare: esses valores só
    entram na cadeia acrescentados por um proxy, nunca pelo cliente, que só controla o que
    fica à esquerda do próprio IP. Se ainda assim sobrar a borda do Cloudflare, vale o
    ``CF-Connecting-IP`` que o próprio Cloudflare grava.
    """

    forwarded = request.META.get("HTTP_X_FORWARDED_FOR", "")
    remote = request.META.get("REMOTE_ADDR", "")
    if not forwarded:
        address = _parse(remote) if remote else None
        return str(address) if address else None

    num_proxies = getattr(settings, "TRUSTED_PROXY_COUNT", 1)
    rest_framework = getattr(settings, "REST_FRAMEWORK", None)
    if isinstance(rest_framework, dict) and "NUM_PROXIES" in rest_framework:
        num_proxies = rest_framework["NUM_PROXIES"]
    parts = [part.strip() for part in forwarded.split(",") if part.strip()]
    if not parts:
        address = _parse(remote) if remote else None
        return str(address) if address else None

    index = len(parts) - min(max(int(num_proxies or 1), 1), len(parts))
    address = _parse(parts[index])
    while address is not None and index > 0 and _is_infrastructure(address):
        candidate = _parse(parts[index - 1])
        if candidate is None:
            break
        index -= 1
        address = candidate
    if address is not None and _is_infrastructure(address) and not _is_internal(address):
        connecting = _parse(request.META.get("HTTP_CF_CONNECTING_IP", "") or "")
        if connecting is not None and not _is_infrastructure(connecting):
            return str(connecting)
    return str(address) if address is not None else None
