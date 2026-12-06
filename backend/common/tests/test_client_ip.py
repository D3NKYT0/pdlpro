from django.test import RequestFactory, override_settings

from common.client_ip import extract_client_ip

factory = RequestFactory()


def ip_of(forwarded: str | None = None, remote: str = "10.0.0.4", **meta) -> str | None:
    headers = {"REMOTE_ADDR": remote, **meta}
    if forwarded is not None:
        headers["HTTP_X_FORWARDED_FOR"] = forwarded
    return extract_client_ip(factory.get("/", **headers))


@override_settings(TRUSTED_PROXY_COUNT=2, REST_FRAMEWORK={"NUM_PROXIES": 2})
def test_two_hops_keep_the_counted_client():
    assert ip_of("203.0.113.10, 10.0.0.4") == "203.0.113.10"
    assert ip_of("198.51.100.99, 203.0.113.10, 10.0.0.4") == "203.0.113.10"


@override_settings(TRUSTED_PROXY_COUNT=2, REST_FRAMEWORK={"NUM_PROXIES": 2})
def test_skips_cloudflare_edge_behind_an_extra_host_proxy():
    # Cloudflare → proxy do host → nginx do painel: a contagem 2 cairia na borda do Cloudflare.
    assert ip_of("189.6.10.20, 104.22.182.103, 172.18.0.1") == "189.6.10.20"
    assert ip_of("2804:14c:1::5, 2606:4700:10::1, 172.18.0.1") == "2804:14c:1::5"


@override_settings(TRUSTED_PROXY_COUNT=2, REST_FRAMEWORK={"NUM_PROXIES": 2})
def test_skips_internal_hops():
    assert ip_of("189.6.10.20, 192.168.1.10, 172.18.0.1") == "189.6.10.20"


@override_settings(TRUSTED_PROXY_COUNT=2, REST_FRAMEWORK={"NUM_PROXIES": 2})
def test_client_cannot_spoof_by_prepending_values():
    # Quem fala direto com a origem só controla o que fica à esquerda do próprio IP.
    assert ip_of("1.2.3.4, 104.22.182.103, 198.51.100.7, 172.18.0.1") == "198.51.100.7"
    assert ip_of("10.0.0.9, 198.51.100.7, 172.18.0.1", HTTP_CF_CONNECTING_IP="1.2.3.4") == "198.51.100.7"


@override_settings(TRUSTED_PROXY_COUNT=2, REST_FRAMEWORK={"NUM_PROXIES": 2})
def test_uses_cf_connecting_ip_when_only_the_edge_is_left():
    assert ip_of("104.22.182.103, 172.18.0.1", HTTP_CF_CONNECTING_IP="189.6.10.20") == "189.6.10.20"
    assert ip_of("104.22.182.103, 172.18.0.1", HTTP_CF_CONNECTING_IP="162.158.1.1") == "104.22.182.103"


@override_settings(TRUSTED_PROXY_COUNT=2, REST_FRAMEWORK={"NUM_PROXIES": 2}, TRUSTED_PROXY_CIDRS=("198.51.100.0/24",))
def test_extra_trusted_cidrs():
    assert ip_of("189.6.10.20, 198.51.100.7, 172.18.0.1") == "189.6.10.20"


def test_falls_back_to_remote_addr_and_rejects_garbage():
    assert ip_of(None, remote="203.0.113.5") == "203.0.113.5"
    assert ip_of("not-an-ip") is None
