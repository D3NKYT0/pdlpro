"""Normalização e hash dos dados de cliente (regras da Conversions API)."""

import hashlib

from apps.marketing.domain.entities import BrowserContext, UserIdentity
from apps.marketing.domain.hashing import (
    build_user_data,
    clean_fbc,
    clean_fbp,
    fbc_from_fbclid,
    has_match_keys,
    is_valid_event_id,
    normalize_name,
    sanitize_custom_data,
)


def _h(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


def test_user_data_hashes_identity_and_keeps_browser_signals_in_clear():
    identity = UserIdentity(
        external_id="7F1C",
        email="  Jogador@Exemplo.COM ",
        first_name="João",
        last_name="da Silva-Neto",
        country="BR",
    )
    context = BrowserContext(
        ip="203.0.113.9",
        user_agent="Mozilla/5.0",
        fbp="fb.1.1700000000000.123456789",
        fbc="fb.1.1700000000000.AbC_123",
    )

    data = build_user_data(identity, context)

    assert data["em"] == [_h("jogador@exemplo.com")]
    assert data["fn"] == [_h("joão")]
    assert data["ln"] == [_h("dasilvaneto")]
    assert data["country"] == [_h("br")]
    assert data["external_id"] == [_h("7f1c")]
    assert data["client_ip_address"] == "203.0.113.9"
    assert data["client_user_agent"] == "Mozilla/5.0"
    assert data["fbp"] == "fb.1.1700000000000.123456789"
    assert data["fbc"] == "fb.1.1700000000000.AbC_123"
    assert "Jogador@Exemplo.COM" not in str(data)


def test_user_data_skips_empty_and_malformed_fields():
    data = build_user_data(
        UserIdentity(external_id="", email="", country="Brasil"),
        BrowserContext(fbp="not-a-cookie", fbc="fb.1.x.y"),
    )

    assert data == {}
    assert has_match_keys(data) is False


def test_match_keys_require_ip_and_agent_or_an_identifier():
    assert has_match_keys({"client_ip_address": "1.1.1.1"}) is False
    assert has_match_keys({"client_ip_address": "1.1.1.1", "client_user_agent": "UA"}) is True
    assert has_match_keys({"fbp": "fb.1.1700000000000.1"}) is True


def test_fbc_is_built_from_fbclid_only_when_valid():
    assert fbc_from_fbclid("IwAR_abc-1", 1700000000123) == "fb.1.1700000000123.IwAR_abc-1"
    assert fbc_from_fbclid("bad value!", 1700000000123) == ""
    assert clean_fbc(fbc_from_fbclid("IwAR_abc-1", 1700000000123))
    assert clean_fbp("fb.1.1700000000000.42") == "fb.1.1700000000000.42"


def test_event_id_format():
    assert is_valid_event_id("pv.3f2a9c1e-77")
    assert not is_valid_event_id("short")
    assert not is_valid_event_id("has space in it")
    assert not is_valid_event_id("x" * 101)


def test_name_normalization_removes_digits_spaces_and_punctuation():
    assert normalize_name(" Maria-José 2 ") == "mariajosé"


def test_custom_data_is_whitelisted_and_bounded():
    clean = sanitize_custom_data(
        {
            "value": "49.999",
            "currency": "usd",
            "content_name": "client_full",
            "content_ids": ["a", 2, {"x": 1}],
            "email": "leak@example.com",
            "method": True,
        }
    )

    assert clean == {"value": 50.0, "currency": "USD", "content_name": "client_full", "content_ids": ["a", "2"]}
    assert sanitize_custom_data({"value": -1}) == {}
    assert sanitize_custom_data({"value": 10**9}) == {}
    assert sanitize_custom_data({"value": 10}) == {"value": 10.0, "currency": "BRL"}
    assert sanitize_custom_data({"currency": "real"}) == {}


def test_pixel_ids_and_tokens_are_parsed_and_paired():
    from apps.marketing.domain.entities import MetaPixel
    from apps.marketing.domain.pixels import pair_pixels, parse_pixel_ids

    assert parse_pixel_ids(" 111111111111111 ;222222222222222\n111111111111111, abc ") == [
        "111111111111111",
        "222222222222222",
    ]
    pixels, error = pair_pixels("111111111111111,222222222222222", "tok")
    assert error == ""
    assert pixels == (MetaPixel("111111111111111", "tok"), MetaPixel("222222222222222", "tok"))
    assert pair_pixels("111111111111111,222222222222222", "a,b")[0][1] == MetaPixel("222222222222222", "b")
    assert pair_pixels("111111111111111", "a,b") == ((), "tokens_mismatch")
    assert pair_pixels("", "tok") == ((), "")
    assert pair_pixels("111111111111111", "") == ((), "")


def test_pair_pixels_accepts_the_same_token_on_two_pixels():
    from apps.marketing.domain.pixels import pair_pixels

    pixels, error = pair_pixels("111111111111111,222222222222222,333333333333333", "tok-a,tok-b,tok-a")
    assert error == ""
    assert [(p.pixel_id, p.access_token) for p in pixels] == [
        ("111111111111111", "tok-a"),
        ("222222222222222", "tok-b"),
        ("333333333333333", "tok-a"),
    ]


def test_rebuild_capi_tokens_keeps_each_pixel_token_and_reports_missing():
    from apps.marketing.domain.pixels import rebuild_capi_tokens

    assert rebuild_capi_tokens("111111", "tok-a,tok-b", "111111", general=None, overrides={}) == (None, [])
    assert rebuild_capi_tokens("111111,222222", "tok-a,tok-b", "222222,111111", general=None, overrides={}) == ("tok-b,tok-a", [])
    assert rebuild_capi_tokens("111111,222222", "tok-a,tok-b", "222222,333333", general=None, overrides={}) == (None, ["333333"])
    assert rebuild_capi_tokens("111111", "tok-s", "111111,222222", general=None, overrides={}) == ("tok-s", [])
    assert rebuild_capi_tokens("111111,222222", "tok-a,tok-b", "111111,222222", general="tok-n", overrides={}) == ("tok-n", [])
    assert rebuild_capi_tokens("", "", "111111", general=None, overrides={}) == (None, [])
    assert rebuild_capi_tokens("111111", "tok-a", "111111", general=None, overrides={"111111": ""}) == ("", [])
    assert rebuild_capi_tokens("111111", "tok-a", "", general=None, overrides={}) == (None, [])


def test_engagement_custom_data_keeps_bounded_integers():
    assert sanitize_custom_data({"engaged_seconds": 61.9, "page_count": "3"}) == {"engaged_seconds": 61, "page_count": 3}
    assert sanitize_custom_data({"engaged_seconds": -1, "page_count": 1001}) == {}
    assert sanitize_custom_data({"engaged_seconds": True, "page_count": "x"}) == {}
    assert sanitize_custom_data({"engaged_seconds": 86_400}) == {"engaged_seconds": 86_400}
