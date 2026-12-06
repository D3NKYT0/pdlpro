"""TLS opcional na conexão SQLAlchemy do banco Lineage."""

from __future__ import annotations

import logging
import ssl

import pytest

from apps.server.domain.exceptions import LineageSslFileMissingError
from apps.server.infrastructure.lineage_ssl import (
    build_lineage_connect_args,
    lineage_connect_args_from_settings,
    require_lineage_ssl_files,
)


def test_ssl_disabled_keeps_plain_connection():
    assert build_lineage_connect_args(ssl_enabled=False) == {}


def test_ssl_with_verification_requires_certificate():
    args = build_lineage_connect_args(ssl_enabled=True, verify=True, ca="/etc/ssl/game-ca.pem")
    assert args["ssl"]["ca"] == "/etc/ssl/game-ca.pem"
    assert args["ssl"]["verify_mode"] == ssl.CERT_REQUIRED
    assert args["ssl"]["check_hostname"] is True


def test_ssl_without_verification_encrypts_only():
    args = build_lineage_connect_args(ssl_enabled=True, verify=False)
    assert args["ssl"]["verify_mode"] == ssl.CERT_NONE
    assert args["ssl"]["check_hostname"] is False


def test_settings_adapter_reads_lineage_flags(settings, tmp_path):
    ca = tmp_path / "ca.pem"
    ca.write_text("-----BEGIN CERTIFICATE-----\n", encoding="utf-8")
    settings.LINEAGE_DB_SSL = True
    settings.LINEAGE_DB_SSL_VERIFY = True
    settings.LINEAGE_DB_SSL_CA = str(ca)
    settings.LINEAGE_DB_SSL_CERT = ""
    settings.LINEAGE_DB_SSL_KEY = ""
    args = lineage_connect_args_from_settings(settings)
    assert args["ssl"]["ca"] == str(ca)


def test_missing_ca_raises_clear_error_instead_of_file_not_found(settings, tmp_path, caplog):
    missing = tmp_path / "secrets" / "ca.pem"
    settings.LINEAGE_DB_SSL = True
    settings.LINEAGE_DB_SSL_VERIFY = True
    settings.LINEAGE_DB_SSL_CA = str(missing)
    settings.LINEAGE_DB_SSL_CERT = ""
    settings.LINEAGE_DB_SSL_KEY = ""
    with caplog.at_level(logging.ERROR), pytest.raises(LineageSslFileMissingError) as info:
        lineage_connect_args_from_settings(settings)
    assert info.value.status_code == 503
    assert info.value.error_code == "LINEAGE_SSL_FILE_MISSING"
    assert info.value.missing_paths == (str(missing),)
    assert str(missing) not in info.value.message
    assert str(missing) in caplog.text
    assert "secrets/lineage-mysql" in caplog.text


def test_missing_client_key_is_reported_with_existing_ca(tmp_path):
    ca = tmp_path / "ca.pem"
    ca.write_text("x", encoding="utf-8")
    args = build_lineage_connect_args(
        ssl_enabled=True, ca=str(ca), cert=str(ca), key=str(tmp_path / "client-key.pem")
    )
    with pytest.raises(LineageSslFileMissingError) as info:
        require_lineage_ssl_files(args)
    assert info.value.missing_paths == (str(tmp_path / "client-key.pem"),)


def test_ssl_off_ignores_stale_ca_path(settings):
    settings.LINEAGE_DB_SSL = False
    settings.LINEAGE_DB_SSL_CA = "/run/secrets/lineage-mysql/ca.pem"
    assert lineage_connect_args_from_settings(settings) == {}


def test_ssl_without_ca_uses_system_store_without_file_check():
    args = build_lineage_connect_args(ssl_enabled=True, verify=True)
    assert require_lineage_ssl_files(args) is args


def test_default_settings_keep_ssl_off(settings):
    assert settings.LINEAGE_DB_SSL is False
    assert lineage_connect_args_from_settings(settings) == {}
