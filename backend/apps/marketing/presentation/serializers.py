"""Serializers HTTP do rastreamento de conversões."""

from __future__ import annotations

from urllib.parse import urlsplit, urlunsplit

from rest_framework import serializers

from apps.marketing.domain.entities import BROWSER_EVENTS


def clean_source_url(value: str) -> str:
    """Aceita só http(s) e remove query string e fragmento (podem carregar tokens)."""

    value = (value or "").strip()
    if not value:
        return ""
    parts = urlsplit(value)
    if parts.scheme not in {"http", "https"} or not parts.netloc:
        return ""
    return urlunsplit((parts.scheme, parts.netloc, parts.path, "", ""))[:500]


class AttributionTouchSerializer(serializers.Serializer):
    """Uma origem de visita (UTMs, click IDs, referrer, página de entrada)."""

    utm_source = serializers.CharField(required=False, allow_blank=True, default="", max_length=120)
    utm_medium = serializers.CharField(required=False, allow_blank=True, default="", max_length=120)
    utm_campaign = serializers.CharField(required=False, allow_blank=True, default="", max_length=200)
    utm_content = serializers.CharField(required=False, allow_blank=True, default="", max_length=200)
    utm_term = serializers.CharField(required=False, allow_blank=True, default="", max_length=200)
    fbclid = serializers.CharField(required=False, allow_blank=True, default="", max_length=500)
    gclid = serializers.CharField(required=False, allow_blank=True, default="", max_length=500)
    ttclid = serializers.CharField(required=False, allow_blank=True, default="", max_length=500)
    referrer = serializers.CharField(required=False, allow_blank=True, default="", max_length=500)
    landing_path = serializers.CharField(required=False, allow_blank=True, default="", max_length=300)
    captured_at = serializers.DateTimeField(required=False, allow_null=True, default=None)

    def validate_referrer(self, value: str) -> str:
        return clean_source_url(value)

    def validate_landing_path(self, value: str) -> str:
        value = (value or "").split("?", 1)[0].split("#", 1)[0]
        return value if value.startswith("/") else ""


class BrowserSignalsSerializer(serializers.Serializer):
    """Sinais do Pixel lidos no navegador (``_fbp``/``_fbc``) e a página atual."""

    fbp = serializers.CharField(required=False, allow_blank=True, default="", max_length=120)
    fbc = serializers.CharField(required=False, allow_blank=True, default="", max_length=600)
    fbclid = serializers.CharField(required=False, allow_blank=True, default="", max_length=500)
    event_source_url = serializers.CharField(required=False, allow_blank=True, default="", max_length=2000)

    def validate_event_source_url(self, value: str) -> str:
        return clean_source_url(value)


class TrackEventSerializer(BrowserSignalsSerializer):
    """Evento do Pixel a ser repetido pela Conversions API com o mesmo ``event_id``."""

    event_name = serializers.ChoiceField(choices=sorted(BROWSER_EVENTS))
    event_id = serializers.RegexField(r"^[A-Za-z0-9._:\-]{8,100}$")
    marketing_consent = serializers.BooleanField()
    custom_data = serializers.DictField(required=False, default=dict)

    def validate_custom_data(self, value: dict) -> dict:
        if len(value) > 20:
            raise serializers.ValidationError("too many keys")
        return value


class MarketingStateSerializer(BrowserSignalsSerializer):
    """Estado do navegador de um jogador logado: consentimento e atribuição."""

    marketing_consent = serializers.BooleanField()
    first_touch = AttributionTouchSerializer(required=False, allow_null=True, default=None)
    last_touch = AttributionTouchSerializer(required=False, allow_null=True, default=None)


