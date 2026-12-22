"""O configurador de .env só acrescenta chaves ausentes e preserva valores existentes."""

from __future__ import annotations

import os
import shutil
import stat
import subprocess
from pathlib import Path

import pytest

from common.tests.fake_docker import compose_commands, install_fake_compose_docker

REPO_ROOT = Path(__file__).resolve().parents[3]
COMMON_SH = REPO_ROOT / "scripts" / "lib" / "common.sh"
CONFIGURE = REPO_ROOT / "scripts" / "configure-production.sh"


def _bash() -> str:
    for candidate in (
        Path(r"C:\Program Files\Git\bin\bash.exe"),
        Path(r"C:\Program Files\Git\usr\bin\bash.exe"),
    ):
        if candidate.is_file():
            return str(candidate)
    found = shutil.which("bash")
    if found:
        lowered = found.lower()
        if "system32" in lowered or "windowsapps" in lowered:
            pytest.skip("o bash do WSL não enxerga os scripts do repositório; use Git Bash")
        return found
    pytest.fail("bash é necessário para testar o configurador de .env")


def _bash_path(path: Path) -> str:
    posix = path.resolve().as_posix()
    if len(posix) >= 2 and posix[1] == ":":
        return f"/{posix[0].lower()}{posix[2:]}"
    return posix


def _run_merge(env_file: Path) -> subprocess.CompletedProcess[str]:
    script = f"""
set -euo pipefail
source "{COMMON_SH.as_posix()}"
merge_missing_env_keys
"""
    return subprocess.run(
        [_bash(), "-c", script],
        env={**os.environ, "PDL_ENV_FILE": _bash_path(env_file)},
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )


def _run_configure(
    env_file: Path,
    backup_dir: Path,
    *args: str,
    skip_docker: bool = True,
    extra_env: dict[str, str] | None = None,
) -> subprocess.CompletedProcess[str]:
    env = os.environ.copy()
    env["PDL_ENV_FILE"] = _bash_path(env_file)
    env["PDL_CONFIG_BACKUP_DIR"] = _bash_path(backup_dir)
    if skip_docker:
        env["PDL_SKIP_DOCKER"] = "1"
    else:
        env.pop("PDL_SKIP_DOCKER", None)
    if extra_env:
        env.update(extra_env)
    return subprocess.run(
        [_bash(), _bash_path(CONFIGURE), *args],
        env=env,
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )


def _read(env_file: Path, key: str) -> str:
    for line in env_file.read_text(encoding="utf-8").splitlines():
        if line.startswith(f"{key}="):
            return line.split("=", 1)[1]
    raise AssertionError(f"{key} ausente em {env_file}")


def _count(env_file: Path, key: str) -> int:
    return sum(
        1
        for line in env_file.read_text(encoding="utf-8").splitlines()
        if line.startswith(f"{key}=")
    )


def _production_stub() -> str:
    return (
        "DEBUG=false\n"
        "SECRET_KEY=aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\n"
        "DJANGO_SETTINGS_MODULE=core.settings.production\n"
        "DOMAIN=painel.example.com\n"
        "APP_BIND_ADDRESS=127.0.0.1\n"
        "APP_HTTP_PORT=9090\n"
        "DB_NAME=pdl\n"
        "DB_USER=pdl\n"
        "DB_PASSWORD=StrongProductionPass1\n"
    )


def test_merge_adds_missing_denkynho_keys_without_changing_existing_values(tmp_path: Path):
    env_file = tmp_path / ".env"
    env_file.write_text(
        "SECRET_KEY=existing-production-secret-value-with-enough-length\n"
        "DOMAIN=painel.example.com\n"
        "DENKYNHO_LLM_ENABLED=true\n",
        encoding="utf-8",
    )

    result = _run_merge(env_file)

    assert result.returncode == 0, result.stdout + result.stderr
    assert _read(env_file, "SECRET_KEY") == "existing-production-secret-value-with-enough-length"
    assert _read(env_file, "DOMAIN") == "painel.example.com"
    assert _read(env_file, "DENKYNHO_LLM_ENABLED") == "true"
    assert _read(env_file, "DENKYNHO_LLM_PROVIDER") == "ollama"
    assert _count(env_file, "DENKYNHO_LLM_API_URL") == 1
    assert _count(env_file, "DENKYNHO_LLM_API_KEY") == 1
    assert _read(env_file, "LINEAGE_DB_SSL") == "false"
    assert _count(env_file, "PDL_DATA_ENCRYPTION_KEY") == 1
    assert "openai/gpt-oss" not in env_file.read_text(encoding="utf-8")


def test_merge_does_not_duplicate_empty_or_present_keys(tmp_path: Path):
    env_file = tmp_path / ".env"
    env_file.write_text(
        "DENKYNHO_LLM_API_KEY=\n"
        "DENKYNHO_LLM_PROVIDER=remote\n"
        "DENKYNHO_LLM_API_URL=https://api.groq.com/openai/v1\n",
        encoding="utf-8",
    )

    result = _run_merge(env_file)

    assert result.returncode == 0, result.stdout + result.stderr
    assert _count(env_file, "DENKYNHO_LLM_API_KEY") == 1
    assert _read(env_file, "DENKYNHO_LLM_API_KEY") == ""
    assert _read(env_file, "DENKYNHO_LLM_PROVIDER") == "remote"
    assert _read(env_file, "DENKYNHO_LLM_API_URL") == "https://api.groq.com/openai/v1"


def test_configure_production_adds_missing_keys_and_keeps_llm_off(tmp_path: Path):
    env_file = tmp_path / ".env"
    env_file.write_text(_production_stub() + "DENKYNHO_LLM_ENABLED=false\n", encoding="utf-8")
    backup_dir = tmp_path / "backups"

    result = _run_configure(env_file, backup_dir, "-y")

    assert result.returncode == 0, result.stdout + result.stderr
    assert _read(env_file, "DOMAIN") == "painel.example.com"
    assert _read(env_file, "APP_BIND_ADDRESS") == "127.0.0.1"
    assert _read(env_file, "APP_HTTP_PORT") == "9090"
    assert _read(env_file, "SECRET_KEY") == "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
    assert _read(env_file, "DB_PASSWORD") == "StrongProductionPass1"
    assert _read(env_file, "DENKYNHO_LLM_ENABLED") == "false"
    assert _read(env_file, "DENKYNHO_LLM_PROVIDER") == "ollama"
    assert _read(env_file, "DENKYNHO_EMBEDDINGS_ENABLED") == "false"
    assert _count(env_file, "DENKYNHO_LLM_API_KEY") == 1
    assert len(_read(env_file, "PDL_DATA_ENCRYPTION_KEY")) >= 32
    assert len(_read(env_file, "BACKUP_ENCRYPTION_KEY")) >= 32


def test_configure_production_keeps_encryption_keys_when_rotating_secret(tmp_path: Path):
    fernet = "MDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDA="
    backup_key = "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb"
    env_file = tmp_path / ".env"
    env_file.write_text(
        _production_stub()
        + f"PDL_DATA_ENCRYPTION_KEY={fernet}\n"
        + f"BACKUP_ENCRYPTION_KEY={backup_key}\n",
        encoding="utf-8",
    )

    result = _run_configure(env_file, tmp_path / "backups", "-y", "--rotate-secret-key")

    assert result.returncode == 0, result.stdout + result.stderr
    assert _read(env_file, "SECRET_KEY") != "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
    assert _read(env_file, "PDL_DATA_ENCRYPTION_KEY") == fernet
    assert _read(env_file, "BACKUP_ENCRYPTION_KEY") == backup_key


def test_configure_production_preserves_existing_embeddings_flag(tmp_path: Path):
    env_file = tmp_path / ".env"
    env_file.write_text(
        _production_stub() + "DENKYNHO_EMBEDDINGS_ENABLED=true\n",
        encoding="utf-8",
    )

    result = _run_configure(env_file, tmp_path / "backups", "-y")

    assert result.returncode == 0, result.stdout + result.stderr
    assert _read(env_file, "DENKYNHO_EMBEDDINGS_ENABLED") == "true"


def test_configure_production_enables_remote_without_clobbering_domain(tmp_path: Path):
    env_file = tmp_path / ".env"
    env_file.write_text(_production_stub() + "DENKYNHO_LLM_ENABLED=false\n", encoding="utf-8")

    result = _run_configure(
        env_file,
        tmp_path / "backups",
        "-y",
        "--denkynho-provider",
        "remote",
        "--denkynho-api-url",
        "https://api.groq.com/openai/v1",
        "--denkynho-api-key",
        "gsk-test-not-for-logs",
        "--denkynho-model",
        "openai/gpt-oss-20b",
    )

    output = result.stdout + result.stderr
    assert result.returncode == 0, output
    assert "gsk-test-not-for-logs" not in output
    assert _read(env_file, "DOMAIN") == "painel.example.com"
    assert _read(env_file, "APP_BIND_ADDRESS") == "127.0.0.1"
    assert _read(env_file, "APP_HTTP_PORT") == "9090"
    assert _read(env_file, "SECRET_KEY") == "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
    assert _read(env_file, "DB_PASSWORD") == "StrongProductionPass1"
    assert _read(env_file, "DENKYNHO_LLM_ENABLED") == "true"
    assert _read(env_file, "DENKYNHO_LLM_PROVIDER") == "remote"
    assert _read(env_file, "DENKYNHO_LLM_API_URL") == "https://api.groq.com/openai/v1"
    assert _read(env_file, "DENKYNHO_LLM_API_KEY") == "gsk-test-not-for-logs"
    assert _read(env_file, "DENKYNHO_LLM_MODEL") == "openai/gpt-oss-20b"


def test_configure_production_rejects_remote_without_model_when_still_on_ollama(tmp_path: Path):
    env_file = tmp_path / ".env"
    original = (
        _production_stub()
        + "DENKYNHO_LLM_PROVIDER=ollama\n"
        + "DENKYNHO_LLM_MODEL=qwen3.5:4b\n"
    )
    env_file.write_text(original, encoding="utf-8")

    result = _run_configure(
        env_file,
        tmp_path / "backups",
        "-y",
        "--denkynho-provider",
        "remote",
        "--denkynho-api-url",
        "https://api.groq.com/openai/v1",
    )

    assert result.returncode != 0
    assert "denkynho-model" in (result.stdout + result.stderr)
    assert env_file.read_text(encoding="utf-8") == original
    assert _read(env_file, "DENKYNHO_LLM_PROVIDER") == "ollama"
    assert _read(env_file, "DENKYNHO_LLM_MODEL") == "qwen3.5:4b"


def test_configure_production_skip_docker_can_replace_weak_password(tmp_path: Path):
    env_file = tmp_path / ".env"
    env_file.write_text(
        "DEBUG=false\n"
        "SECRET_KEY=change-me-to-a-long-random-string-at-least-50-chars\n"
        "DJANGO_SETTINGS_MODULE=core.settings.development\n"
        "DOMAIN=painel.example.com\n"
        "DB_NAME=pdl\n"
        "DB_USER=pdl\n"
        "DB_PASSWORD=pdl\n",
        encoding="utf-8",
    )

    result = _run_configure(env_file, tmp_path / "backups", "-y", "--domain", "painel.example.com")

    output = result.stdout + result.stderr
    assert result.returncode == 0, output
    assert _read(env_file, "DB_PASSWORD") != "pdl"
    assert len(_read(env_file, "DB_PASSWORD")) >= 16
    assert _read(env_file, "SECRET_KEY") != "change-me-to-a-long-random-string-at-least-50-chars"
    assert "PDL_SKIP_DOCKER=1" in output


def test_configure_production_generates_a_redis_password_and_uses_it_in_the_url(tmp_path: Path):
    env_file = tmp_path / ".env"
    env_file.write_text(_production_stub(), encoding="utf-8")

    result = _run_configure(env_file, tmp_path / "backups", "-y")

    assert result.returncode == 0, result.stdout + result.stderr
    redis_password = _read(env_file, "REDIS_PASSWORD")
    assert len(redis_password) >= 16
    assert redis_password not in (result.stdout + result.stderr)
    assert _read(env_file, "REDIS_URL") == f"redis://:{redis_password}@redis:6379/0"
    assert _count(env_file, "REDIS_PASSWORD") == 1


def test_configure_production_keeps_a_strong_redis_password_until_asked_to_rotate(tmp_path: Path):
    env_file = tmp_path / ".env"
    strong = "b1a2c3d4e5f6a7b8c9d0e1f2"
    env_file.write_text(_production_stub() + f"REDIS_PASSWORD={strong}\n", encoding="utf-8")

    kept = _run_configure(env_file, tmp_path / "backups", "-y")

    assert kept.returncode == 0, kept.stdout + kept.stderr
    assert _read(env_file, "REDIS_PASSWORD") == strong

    rotated = _run_configure(env_file, tmp_path / "backups", "-y", "--rotate-redis-password")

    assert rotated.returncode == 0, rotated.stdout + rotated.stderr
    assert _read(env_file, "REDIS_PASSWORD") != strong
    assert _read(env_file, "REDIS_URL").startswith("redis://:")


def test_configure_production_writes_a_config_backup(tmp_path: Path):
    env_file = tmp_path / ".env"
    env_file.write_text(_production_stub(), encoding="utf-8")
    backup_dir = tmp_path / "backups"

    result = _run_configure(env_file, backup_dir, "-y")

    assert result.returncode == 0, result.stdout + result.stderr
    backups = list(backup_dir.glob("env.*.backup"))
    assert len(backups) == 1
    mode = stat.S_IMODE(backups[0].stat().st_mode)
    assert mode == 0o600 or os.name == "nt"


def test_configure_production_writes_redis_password_before_compose(tmp_path: Path):
    env_file = tmp_path / ".env"
    env_file.write_text(
        "DEBUG=false\n"
        "SECRET_KEY=change-me-to-a-long-random-string-at-least-50-chars\n"
        "DJANGO_SETTINGS_MODULE=core.settings.development\n"
        "DOMAIN=l2saga.club\n"
        "DB_NAME=pdl\n"
        "DB_USER=pdl\n"
        "DB_PASSWORD=pdl\n"
        "REDIS_PASSWORD=\n"
        "REDIS_URL=redis://redis:6379/0\n",
        encoding="utf-8",
    )
    bin_dir, _state = install_fake_compose_docker(tmp_path)
    path = f"{_bash_path(bin_dir)}:{os.environ.get('PATH', '')}"

    result = _run_configure(
        env_file,
        tmp_path / "backups",
        "-y",
        "--domain",
        "l2saga.club",
        skip_docker=False,
        extra_env={"PATH": path},
    )

    output = result.stdout + result.stderr
    assert result.returncode == 0, output
    assert "REDIS_PASSWORD is required" not in output
    redis_password = _read(env_file, "REDIS_PASSWORD")
    assert len(redis_password) >= 16
    assert _read(env_file, "REDIS_URL") == f"redis://:{redis_password}@redis:6379/0"
    assert _read(env_file, "DB_PASSWORD") != "pdl"


RUNNING_APP_SERVICES = ("backend", "asgi", "celery_worker", "web")


def _configure_with_running_services(tmp_path: Path, extra_env: dict[str, str] | None = None):
    env_file = tmp_path / ".env"
    env_file.write_text(
        _production_stub() + "REDIS_PASSWORD=StrongRedisPassword123\n",
        encoding="utf-8",
    )
    bin_dir, state_dir = install_fake_compose_docker(tmp_path, running=RUNNING_APP_SERVICES)
    result = _run_configure(
        env_file,
        tmp_path / "backups",
        "-y",
        skip_docker=False,
        extra_env={"PATH": f"{_bash_path(bin_dir)}:{os.environ.get('PATH', '')}", **(extra_env or {})},
    )
    return result, compose_commands(state_dir)


def test_configure_production_recreates_running_services_to_apply_the_new_env(tmp_path: Path):
    result, commands = _configure_with_running_services(tmp_path)

    assert result.returncode == 0, result.stdout + result.stderr
    assert "up -d --no-deps --force-recreate backend asgi celery_worker web" in commands


def test_configure_production_defers_recreation_when_a_deploy_follows(tmp_path: Path):
    result, commands = _configure_with_running_services(
        tmp_path,
        extra_env={"PDL_DEFER_SERVICE_RECREATE": "1"},
    )

    output = result.stdout + result.stderr
    assert result.returncode == 0, output
    assert not [line for line in commands if line.startswith("up ")]
    assert "Recriando" not in output
    assert "deploy" in output.lower()


def test_configure_production_registers_and_removes_the_ollama_overlay(tmp_path: Path):
    env_file = tmp_path / ".env"
    env_file.write_text(_production_stub(), encoding="utf-8")

    enabled = _run_configure(env_file, tmp_path / "backups", "-y", "--denkynho-provider", "ollama")
    assert enabled.returncode == 0, enabled.stdout + enabled.stderr
    assert _read(env_file, "PDL_COMPOSE_OVERLAYS") == "docker-compose.ollama.yml"

    again = _run_configure(env_file, tmp_path / "backups", "-y", "--denkynho-provider", "ollama")
    assert again.returncode == 0, again.stdout + again.stderr
    assert _read(env_file, "PDL_COMPOSE_OVERLAYS") == "docker-compose.ollama.yml"
    assert _count(env_file, "PDL_COMPOSE_OVERLAYS") == 1

    remote = _run_configure(
        env_file,
        tmp_path / "backups",
        "-y",
        "--denkynho-provider",
        "remote",
        "--denkynho-api-url",
        "https://api.groq.com/openai/v1",
        "--denkynho-model",
        "openai/gpt-oss-20b",
    )
    assert remote.returncode == 0, remote.stdout + remote.stderr
    assert _read(env_file, "PDL_COMPOSE_OVERLAYS") == ""


def _compose_args(tmp_path: Path, overlays: str, function: str) -> subprocess.CompletedProcess[str]:
    env_file = tmp_path / ".env"
    env_file.write_text(f"PDL_COMPOSE_OVERLAYS={overlays}\n", encoding="utf-8")
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir(exist_ok=True)
    log = tmp_path / "docker.log"
    docker = bin_dir / "docker"
    docker.write_text(f'#!/usr/bin/env bash\nprintf "%s\\n" "$@" > "{_bash_path(log)}"\n', encoding="utf-8")
    docker.chmod(0o755)
    script = f"""
set -euo pipefail
source "{COMMON_SH.as_posix()}"
{function} up -d --remove-orphans
"""
    return subprocess.run(
        [_bash(), "-c", script],
        env={**os.environ, "PDL_ENV_FILE": _bash_path(env_file), "PATH": f"{_bash_path(bin_dir)}:{os.environ['PATH']}"},
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )


def _compose_files(tmp_path: Path) -> list[str]:
    args = (tmp_path / "docker.log").read_text(encoding="utf-8").splitlines()
    return [Path(args[index + 1]).name for index, value in enumerate(args) if value == "-f"]


@pytest.mark.parametrize(
    ("function", "base"),
    [("production_compose", "docker-compose.prod.yml"), ("compose", "docker-compose.yml")],
)
def test_compose_reapplies_registered_overlays(tmp_path: Path, function: str, base: str):
    result = _compose_args(tmp_path, "docker-compose.ollama.yml", function)

    assert result.returncode == 0, result.stdout + result.stderr
    assert _compose_files(tmp_path) == [base, "docker-compose.ollama.yml"]


def test_compose_without_overlays_uses_only_the_base_file(tmp_path: Path):
    result = _compose_args(tmp_path, "", "production_compose")

    assert result.returncode == 0, result.stdout + result.stderr
    assert _compose_files(tmp_path) == ["docker-compose.prod.yml"]


@pytest.mark.parametrize("overlay", ["../etc/passwd.yml", "docker-compose.inexistente.yml"])
def test_compose_rejects_invalid_or_missing_overlay(tmp_path: Path, overlay: str):
    result = _compose_args(tmp_path, overlay, "production_compose")

    assert result.returncode != 0
    assert "PDL_COMPOSE_OVERLAYS" in result.stdout + result.stderr
    assert not (tmp_path / "docker.log").exists()
