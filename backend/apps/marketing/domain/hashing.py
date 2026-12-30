"""Normalização e hash SHA-256 dos dados de cliente, conforme as regras da Conversions API.

Referência: https://developers.facebook.com/docs/marketing-api/conversions-api/parameters/customer-information-parameters
"""

from __future__ import annotations

import hashlib
import re
import unicodedata
from typing import Any

from apps.marketing.domain.entities import (
    BROWSER_CUSTOM_DATA_KEYS,
    BROWSER_INT_KEYS,
    BrowserContext,
    UserIdentity,
)

EVENT_ID_PATTERN = re.compile(r"^[A-Za-z0-9._:\-]{8,100}$")
_FBP_PATTERN = re.compile(r"^fb\.\d\.\d{10,16}\.\d{1,32}$")
_FBC_PATTERN = re.compile(r"^fb\.\d\.\d{10,16}\.[A-Za-z0-9_\-]{1,500}$")
_FBCLID_PATTERN = re.compile(r"^[A-Za-z0-9_\-]{1,500}$")
_CURRENCY_PATTERN = re.compile(r"^[A-Z]{3}$")
_NAME_STRIP = re.compile(r"[\s\d\W_]+", re.UNICODE)
MAX_VALUE = 1_000_000.0


def sha256(value: str) -> str:
    """Hash hexadecimal minúsculo do texto em UTF-8."""

    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def normalize_email(value: str) -> str:
    return (value or "").strip().lower()


def normalize_name(value: str) -> str:
    """Minúsculas, sem espaços, dígitos ou pontuação. Acentos são preservados em UTF-8."""

    text = unicodedata.normalize("NFC", (value or "").strip().lower())
    return _NAME_STRIP.sub("", text)


def normalize_country(value: str) -> str:
    text = (value or "").strip().lower()
    return text if len(text) == 2 and text.isalpha() else ""


def is_valid_event_id(value: str) -> bool:
    return bool(EVENT_ID_PATTERN.match(value or ""))


def clean_fbp(value: str) -> str:
    value = (value or "").strip()
    return value if _FBP_PATTERN.match(value) else ""


def clean_fbc(value: str) -> str:
    value = (value or "").strip()
    return value if _FBC_PATTERN.match(value) else ""


def fbc_from_fbclid(fbclid: str, created_ms: int) -> str:
    """Monta ``fbc`` no formato ``fb.1.<ms>.<fbclid>`` quando o cookie ``_fbc`` não existe."""

    fbclid = (fbclid or "").strip()
    if not _FBCLID_PATTERN.match(fbclid):
        return ""
    return f"fb.1.{int(created_ms)}.{fbclid}"


def build_user_data(identity: UserIdentity | None, context: BrowserContext) -> dict[str, Any]:
    """Monta ``user_data``: identidade em hash, sinais do navegador em claro."""

    data: dict[str, Any] = {}
    if identity is not None:
        email = normalize_email(identity.email)
        first = normalize_name(identity.first_name)
        last = normalize_name(identity.last_name)
        country = normalize_country(identity.country)
        if email:
            data["em"] = [sha256(email)]
        if first:
            data["fn"] = [sha256(first)]
        if last:
            data["ln"] = [sha256(last)]
        if country:
            data["country"] = [sha256(country)]
        if identity.external_id:
            data["external_id"] = [sha256(str(identity.external_id).strip().lower())]
    if context.ip:
        data["client_ip_address"] = context.ip
    if context.user_agent:
        data["client_user_agent"] = context.user_agent[:500]
    fbp = clean_fbp(context.fbp)
    fbc = clean_fbc(context.fbc)
    if fbp:
        data["fbp"] = fbp
    if fbc:
        data["fbc"] = fbc
    return data


def has_match_keys(user_data: dict[str, Any]) -> bool:
    """A Meta descarta eventos web sem IP + user agent ou outro identificador."""

    if user_data.get("client_ip_address") and user_data.get("client_user_agent"):
        return True
    return any(user_data.get(key) for key in ("em", "external_id", "fbp", "fbc"))


def sanitize_custom_data(raw: dict[str, Any] | None) -> dict[str, Any]:
    """Filtra ``custom_data`` do navegador: chaves conhecidas, tipos simples, valor limitado."""

    clean: dict[str, Any] = {}
    for key, value in (raw or {}).items():
        if key not in BROWSER_CUSTOM_DATA_KEYS:
            continue
        if key == "value":
            try:
                number = float(value)
            except (TypeError, ValueError):
                continue
            if 0 <= number <= MAX_VALUE:
                clean["value"] = round(number, 2)
        elif key == "currency":
            text = str(value or "").strip().upper()
            if _CURRENCY_PATTERN.match(text):
                clean["currency"] = text
        elif key in BROWSER_INT_KEYS:
            if isinstance(value, bool):
                continue
            try:
                number = int(value)
            except (TypeError, ValueError):
                continue
            if 0 <= number <= BROWSER_INT_KEYS[key]:
                clean[key] = number
        elif key == "content_ids":
            if isinstance(value, list):
                ids = [str(item)[:64] for item in value[:10] if isinstance(item, (str, int))]
                if ids:
                    clean["content_ids"] = ids
        elif isinstance(value, (str, int, float)) and not isinstance(value, bool):
            text = str(value).strip()[:120]
            if text:
                clean[key] = text
    if "value" in clean and "currency" not in clean:
        clean["currency"] = "BRL"
    return clean
