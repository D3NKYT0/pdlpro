#!/usr/bin/env bash
set -Eeuo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=lib/common.sh
source "${SCRIPT_DIR}/lib/common.sh"

show_help() {
  cat <<'EOF'
Configura o .env de producao e gerencia a rotacao de segredos.

Uso:
  ./setup.sh configure-production [opcoes]

Opcoes:
  --domain DOMINIO          Dominio publico (padrao: o DOMAIN atual ou pdl.denky.dev.br).
  --bind-address IP         IP HTTP local (padrao: o valor atual ou 0.0.0.0).
  --port PORTA              Porta do proxy reverso (padrao: o valor atual ou 8080).
  --rotate-secrets          Rotaciona SECRET_KEY, DB_PASSWORD e REDIS_PASSWORD.
  --rotate-secret-key       Rotaciona a SECRET_KEY (antiga vai para SECRET_KEY_FALLBACKS).
  --prune-secret-fallbacks  Remove SECRET_KEY_FALLBACKS apos a janela de graca.
  --rotate-data-encryption-key  Rotaciona a Fernet (antiga em PDL_DATA_ENCRYPTION_KEY_FALLBACKS).
  --prune-data-fallbacks    Remove fallbacks Fernet (rode reencrypt antes).
  --rotate-backup-encryption-key  Rotaciona BACKUP_ENCRYPTION_KEY com fallbacks.
  --rotate-db-password      Rotaciona somente a senha PostgreSQL.
  --rotate-redis-password   Rotaciona somente a senha do Redis.
  --apply-pending-rotations Aplica jobs pendentes via manage.py apply_secret_rotations.
  --denkynho-provider MODO  ollama | remote. Liga a geracao nesse modo.
  --denkynho-enabled BOOL   true | false. Padrao true se --denkynho-provider for passado.
  --denkynho-embeddings BOOL  true | false. MiniLM no worker.
  --denkynho-model ID       Tag local ou id da API remota.
  --denkynho-api-url URL    Base OpenAI-compativel (ex.: https://api.groq.com/openai/v1).
  --denkynho-api-key CHAVE  Bearer da API remota (nao e exibida).
  -y, --yes                 Nao solicita confirmacao.
  -h, --help                Exibe esta ajuda.

Sem flags de rotacao, segredos fortes existentes sao preservados. Chaves novas
do .env.example sao acrescentadas sem alterar valores ja definidos. Flags do
Denkynho so mudam as variaveis correspondentes. PDL_DATA_ENCRYPTION_KEY e
BACKUP_ENCRYPTION_KEY sao geradas se estiverem fracas e nao acompanham
--rotate-secret-key. A Fernet usa MultiFernet/fallbacks; PDL_DATA_HMAC_KEY e
estavel e nao rotaciona com a Fernet. Se o banco de producao ja existir, a
senha do role PostgreSQL e atualizada de forma coordenada.

Servicos em execucao sao recriados para ler o .env novo. Com
PDL_DEFER_SERVICE_RECREATE=1 (usado pelo instalador da release) a recriacao
fica para o deploy que vem em seguida.
EOF
}

if [[ "${1:-}" == "--description" ]]; then
  printf 'Configura producao e rotaciona segredos com rollback'
  exit 0
fi

domain="pdl.denky.dev.br"
bind_address="0.0.0.0"
http_port="8080"
domain_flag=0
bind_flag=0
port_flag=0
rotate_secret_key=0
rotate_db_password=0
rotate_redis_password_flag=0
prune_secret_fallbacks=0
rotate_data_key=0
prune_data_fallbacks=0
rotate_backup_key=0
apply_pending_rotations=0
assume_yes=0
denkynho_provider=""
denkynho_enabled=""
denkynho_embeddings=""
denkynho_model=""
denkynho_api_url=""
denkynho_api_key=""

while [[ $# -gt 0 ]]; do
  case "$1" in
    --domain)
      [[ $# -ge 2 ]] || die "--domain exige um valor"
      domain="$2"
      domain_flag=1
      shift
      ;;
    --bind-address)
      [[ $# -ge 2 ]] || die "--bind-address exige um valor"
      bind_address="$2"
      bind_flag=1
      shift
      ;;
    --port)
      [[ $# -ge 2 ]] || die "--port exige um valor"
      http_port="$2"
      port_flag=1
      shift
      ;;
    --rotate-secrets)
      rotate_secret_key=1
      rotate_db_password=1
      rotate_redis_password_flag=1
      ;;
    --rotate-secret-key) rotate_secret_key=1 ;;
    --prune-secret-fallbacks) prune_secret_fallbacks=1 ;;
    --rotate-data-encryption-key) rotate_data_key=1 ;;
    --prune-data-fallbacks) prune_data_fallbacks=1 ;;
    --rotate-backup-encryption-key) rotate_backup_key=1 ;;
    --apply-pending-rotations) apply_pending_rotations=1 ;;
    --rotate-db-password) rotate_db_password=1 ;;
    --rotate-redis-password) rotate_redis_password_flag=1 ;;
    --denkynho-provider)
      [[ $# -ge 2 ]] || die "--denkynho-provider exige ollama ou remote"
      denkynho_provider="$2"
      shift
      ;;
    --denkynho-enabled)
      [[ $# -ge 2 ]] || die "--denkynho-enabled exige true ou false"
      denkynho_enabled="$2"
      shift
      ;;
    --denkynho-embeddings)
      [[ $# -ge 2 ]] || die "--denkynho-embeddings exige true ou false"
      denkynho_embeddings="$2"
      shift
      ;;
    --denkynho-model)
      [[ $# -ge 2 ]] || die "--denkynho-model exige um identificador"
      denkynho_model="$2"
      shift
      ;;
    --denkynho-api-url)
      [[ $# -ge 2 ]] || die "--denkynho-api-url exige uma URL"
      denkynho_api_url="$2"
      shift
      ;;
    --denkynho-api-key)
      [[ $# -ge 2 ]] || die "--denkynho-api-key exige um valor"
      denkynho_api_key="$2"
      shift
      ;;
    -y|--yes) assume_yes=1 ;;
    -h|--help) show_help; exit 0 ;;
    *) die "opcao desconhecida para configure-production: $1" ;;
  esac
  shift
done

had_env=0
[[ -f "$ENV_FILE" ]] && had_env=1
existing_keys=""
[[ "$had_env" -eq 1 ]] && existing_keys="$(list_env_keys)"
ensure_env_file
if [[ "$domain_flag" -eq 0 ]]; then
  existing_domain="$(read_env_value DOMAIN)"
  [[ -n "$existing_domain" ]] && domain="$existing_domain"
fi
if [[ "$bind_flag" -eq 0 ]]; then
  existing_bind="$(read_env_value APP_BIND_ADDRESS)"
  [[ -n "$existing_bind" ]] && bind_address="$existing_bind"
fi
if [[ "$port_flag" -eq 0 ]]; then
  existing_port="$(read_env_value APP_HTTP_PORT)"
  [[ -n "$existing_port" ]] && http_port="$existing_port"
fi

[[ "$domain" =~ ^([a-zA-Z0-9-]+\.)+[a-zA-Z]{2,}$ ]] || die "dominio invalido: $domain"
[[ "$bind_address" =~ ^[0-9]{1,3}(\.[0-9]{1,3}){3}$ ]] || die "IP de bind invalido: $bind_address"
[[ "$http_port" =~ ^[0-9]+$ ]] || die "porta invalida: $http_port"
(( http_port >= 1 && http_port <= 65535 )) || die "a porta deve estar entre 1 e 65535"

[[ "$denkynho_provider" == "" || "$denkynho_provider" == "ollama" || "$denkynho_provider" == "remote" ]] ||
  die "--denkynho-provider deve ser ollama ou remote"
[[ "$denkynho_enabled" == "" || "$denkynho_enabled" == "true" || "$denkynho_enabled" == "false" ]] ||
  die "--denkynho-enabled deve ser true ou false"
[[ "$denkynho_embeddings" == "" || "$denkynho_embeddings" == "true" || "$denkynho_embeddings" == "false" ]] ||
  die "--denkynho-embeddings deve ser true ou false"
if [[ "$denkynho_provider" == "remote" ]]; then
  [[ -n "$denkynho_enabled" ]] || denkynho_enabled=true
  [[ -n "$denkynho_api_url" || -n "$(read_env_value DENKYNHO_LLM_API_URL)" ]] ||
    die "modo remote exige --denkynho-api-url ou DENKYNHO_LLM_API_URL ja definido"
  if [[ -z "$denkynho_model" && "$(read_env_value DENKYNHO_LLM_PROVIDER)" != "remote" ]]; then
    die "modo remote exige --denkynho-model"
  fi
fi
if [[ "$denkynho_provider" == "ollama" && -z "$denkynho_enabled" ]]; then
  denkynho_enabled=true
fi

generate_hex() {
  local byte_count="$1"
  if command -v openssl >/dev/null 2>&1; then
    openssl rand -hex "$byte_count"
  elif command -v od >/dev/null 2>&1; then
    od -An -N "$byte_count" -tx1 /dev/urandom | tr -d ' \n'
  else
    die "openssl ou od e necessario para gerar segredos"
  fi
}

generate_fernet_key() {
  # OpenSSL primeiro: no Git Bash do Windows o `python` do Store é um stub.
  if command -v openssl >/dev/null 2>&1; then
    openssl rand -base64 32 | tr '+/' '-_' | tr -d '\r\n'
    return
  fi
  for py in python3 python; do
    if command -v "$py" >/dev/null 2>&1; then
      if key="$("$py" -c 'import base64,os; print(base64.urlsafe_b64encode(os.urandom(32)).decode())' 2>/dev/null)"; then
        [[ -n "$key" ]] || continue
        printf '%s\n' "$key"
        return
      fi
    fi
  done
  die "python ou openssl e necessario para gerar PDL_DATA_ENCRYPTION_KEY"
}

is_weak_value() {
  local value="$1"
  local minimum_length="$2"
  [[ ${#value} -lt "$minimum_length" || "$value" == change-me-* || "$value" == "pdl" || "$value" =~ [[:space:]] ]]
}

push_csv_fallback() {
  local current="$1"
  local existing="$2"
  local maximum="${3:-3}"
  local result="$current"
  local part
  if [[ -n "$existing" ]]; then
    IFS=',' read -r -a parts <<< "$existing"
    for part in "${parts[@]}"; do
      part="$(printf '%s' "$part" | sed 's/^[[:space:]]*//;s/[[:space:]]*$//')"
      [[ -n "$part" && "$part" != "$current" ]] || continue
      result="${result},${part}"
    done
  fi
  # Mantém no máximo N entradas.
  IFS=',' read -r -a all <<< "$result"
  local joined=""
  local i=0
  for part in "${all[@]}"; do
    (( i >= maximum )) && break
    [[ -n "$part" ]] || continue
    if [[ -z "$joined" ]]; then
      joined="$part"
    else
      joined="${joined},${part}"
    fi
    i=$((i + 1))
  done
  printf '%s' "$joined"
}

utc_now() {
  date -u +'%Y-%m-%dT%H:%M:%SZ'
}

wait_for_database() {
  local attempt
  for attempt in $(seq 1 60); do
    if production_compose exec -T db sh -c 'pg_isready -U "$POSTGRES_USER" -d "$POSTGRES_DB"' >/dev/null 2>&1; then
      return 0
    fi
    sleep 1
  done
  return 1
}

alter_database_password() {
  local database_user="$1"
  local database_name="$2"
  local password="$3"
  local escaped_password

  escaped_password="${password//\'/\'\'}"
  printf 'ALTER ROLE "%s" WITH PASSWORD '\''%s'\'';\n' "$database_user" "$escaped_password" |
    production_compose exec -T db \
      psql -v ON_ERROR_STOP=1 -U "$database_user" -d "$database_name" >/dev/null
}

current_secret_key="$(read_env_value SECRET_KEY)"
current_secret_fallbacks="$(read_env_value SECRET_KEY_FALLBACKS)"
current_db_password="$(read_env_value DB_PASSWORD)"
current_redis_password="$(read_env_value REDIS_PASSWORD)"
current_data_key="$(read_env_value PDL_DATA_ENCRYPTION_KEY)"
current_data_fallbacks="$(read_env_value PDL_DATA_ENCRYPTION_KEY_FALLBACKS)"
current_hmac_key="$(read_env_value PDL_DATA_HMAC_KEY)"
current_backup_key="$(read_env_value BACKUP_ENCRYPTION_KEY)"
current_backup_fallbacks="$(read_env_value BACKUP_ENCRYPTION_KEY_FALLBACKS)"
database_user="$(read_env_value DB_USER)"
database_name="$(read_env_value DB_NAME)"
database_user="${database_user:-pdl}"
database_name="${database_name:-pdl}"

[[ "$database_user" =~ ^[a-zA-Z_][a-zA-Z0-9_]*$ ]] || die "DB_USER invalido no .env"
[[ "$database_name" =~ ^[a-zA-Z_][a-zA-Z0-9_]*$ ]] || die "DB_NAME invalido no .env"

if is_weak_value "$current_secret_key" 50; then
  rotate_secret_key=1
fi
if is_weak_value "$current_db_password" 16 || [[ ! "$current_db_password" =~ ^[a-zA-Z0-9._~-]+$ ]]; then
  rotate_db_password=1
fi
# O Compose de producao exige REDIS_PASSWORD; instalacoes antigas chegam aqui sem a chave.
rotate_redis_password="$rotate_redis_password_flag"
if is_weak_value "$current_redis_password" 16 || [[ ! "$current_redis_password" =~ ^[a-zA-Z0-9._~-]+$ ]]; then
  rotate_redis_password=1
fi

if [[ "$assume_yes" -ne 1 ]]; then
  if [[ ! -t 0 ]]; then
    die "execucao nao interativa exige --yes"
  fi
  printf '\nDominio: https://%s\n' "$domain"
  printf 'Proxy reverso: http://%s:%s\n' "$bind_address" "$http_port"
  [[ "$rotate_secret_key" -eq 1 ]] && printf 'SECRET_KEY: soft-rotate (antiga em SECRET_KEY_FALLBACKS)\n'
  [[ "$prune_secret_fallbacks" -eq 1 ]] && printf 'SECRET_KEY_FALLBACKS: serao removidos\n'
  [[ "$rotate_data_key" -eq 1 ]] && printf 'PDL_DATA_ENCRYPTION_KEY: soft-rotate (MultiFernet)\n'
  [[ "$prune_data_fallbacks" -eq 1 ]] && printf 'PDL_DATA_ENCRYPTION_KEY_FALLBACKS: serao removidos\n'
  [[ "$rotate_backup_key" -eq 1 ]] && printf 'BACKUP_ENCRYPTION_KEY: soft-rotate com fallbacks\n'
  [[ "$rotate_db_password" -eq 1 ]] && printf 'DB_PASSWORD: sera rotacionada\n'
  [[ "$rotate_redis_password" -eq 1 ]] && printf 'REDIS_PASSWORD: sera rotacionada\n'
  [[ "$apply_pending_rotations" -eq 1 ]] && printf 'Jobs pendentes de rotação: serao aplicados via manage.py\n'
  [[ -n "$denkynho_provider" ]] && printf 'Denkynho: provider=%s enabled=%s\n' "$denkynho_provider" "${denkynho_enabled:-true}"
  printf '\nContinuar? [s/N] '
  read -r answer
  [[ "$answer" =~ ^[sS]$ ]] || die "configuracao cancelada"
fi

backup_dir="${PDL_CONFIG_BACKUP_DIR:-${ROOT_DIR}/backups/config}"
mkdir -p "$backup_dir"
chmod 700 "$backup_dir"
backup_path="$(mktemp "${backup_dir}/env.$(date -u +'%Y%m%dT%H%M%SZ').XXXXXX.backup")"
cp -p -- "$ENV_FILE" "$backup_path"
chmod 600 "$backup_path"

new_secret_key="$current_secret_key"
new_secret_fallbacks="$current_secret_fallbacks"
new_db_password="$current_db_password"
new_redis_password="$current_redis_password"
new_data_key="$current_data_key"
new_data_fallbacks="$current_data_fallbacks"
new_hmac_key="$current_hmac_key"
new_backup_key="$current_backup_key"
new_backup_fallbacks="$current_backup_fallbacks"
secret_rotated_at="$(read_env_value SECRET_KEY_ROTATED_AT)"
data_rotated_at="$(read_env_value PDL_DATA_ENCRYPTION_ROTATED_AT)"
[[ "$rotate_secret_key" -eq 1 ]] && {
  if [[ -n "$current_secret_key" ]] && ! is_weak_value "$current_secret_key" 50; then
    new_secret_fallbacks="$(push_csv_fallback "$current_secret_key" "$current_secret_fallbacks" 3)"
  fi
  new_secret_key="$(generate_hex 64)"
  secret_rotated_at="$(utc_now)"
}
[[ "$prune_secret_fallbacks" -eq 1 ]] && new_secret_fallbacks=""
[[ "$rotate_db_password" -eq 1 ]] && new_db_password="$(generate_hex 32)"
[[ "$rotate_redis_password" -eq 1 ]] && new_redis_password="$(generate_hex 24)"
if [[ ${#new_data_key} -lt 32 || "$new_data_key" == change-me-* ]]; then
  new_data_key="$(generate_fernet_key)"
fi
[[ "$rotate_data_key" -eq 1 ]] && {
  if [[ -n "$current_data_key" && ${#current_data_key} -ge 32 && "$current_data_key" != change-me-* ]]; then
    new_data_fallbacks="$(push_csv_fallback "$current_data_key" "$current_data_fallbacks" 3)"
  fi
  new_data_key="$(generate_fernet_key)"
  data_rotated_at="$(utc_now)"
}
[[ "$prune_data_fallbacks" -eq 1 ]] && new_data_fallbacks=""
if [[ ${#new_hmac_key} -lt 32 || "$new_hmac_key" == change-me-* ]]; then
  new_hmac_key="$(generate_hex 32)"
fi
if is_weak_value "$new_backup_key" 32; then
  new_backup_key="$(generate_hex 32)"
fi
[[ "$rotate_backup_key" -eq 1 ]] && {
  if [[ -n "$current_backup_key" ]] && ! is_weak_value "$current_backup_key" 32; then
    new_backup_fallbacks="$(push_csv_fallback "$current_backup_key" "$current_backup_fallbacks" 3)"
  fi
  new_backup_key="$(generate_hex 32)"
}

database_container=""
database_started_for_rotation=0
database_password_changed=0
services_to_recreate=()
docker_ready=0

rollback_on_failure() {
  local status=$?
  trap - EXIT

  if [[ "$status" -ne 0 ]]; then
    warn "Falha durante a configuracao; iniciando rollback..."
    if [[ "$database_password_changed" -eq 1 ]]; then
      alter_database_password "$database_user" "$database_name" "$current_db_password" ||
        warn "nao foi possivel restaurar automaticamente a senha PostgreSQL"
    fi
    cp -p -- "$backup_path" "$ENV_FILE" || true
    chmod 600 "$ENV_FILE" 2>/dev/null || true
    if [[ ${#services_to_recreate[@]} -gt 0 ]]; then
      production_compose up -d --no-deps --force-recreate "${services_to_recreate[@]}" ||
        warn "nao foi possivel recriar todos os servicos com a configuracao anterior"
    fi
    if [[ "$database_started_for_rotation" -eq 1 ]]; then
      production_compose stop db || warn "nao foi possivel restaurar o estado parado do PostgreSQL"
    fi
    warn "O .env anterior foi restaurado."
  fi

  unset current_secret_key current_db_password current_redis_password
  unset new_secret_key new_db_password new_redis_password denkynho_api_key
  unset current_data_key current_backup_key new_data_key new_backup_key
  unset current_secret_fallbacks new_secret_fallbacks current_data_fallbacks new_data_fallbacks
  unset current_hmac_key new_hmac_key current_backup_fallbacks new_backup_fallbacks
  exit "$status"
}
trap rollback_on_failure EXIT

[[ "$had_env" -eq 1 ]] && merge_missing_env_keys

# Compose interpola o YAML inteiro em qualquer comando (`ps`, `up -d db`). Sem
# REDIS_PASSWORD no .env a instalação nova aborta antes de gravar a senha.
set_env_value REDIS_PASSWORD "$new_redis_password"
set_env_value REDIS_URL "redis://:${new_redis_password}@redis:6379/0"
chmod 600 "$ENV_FILE"

# PDL_SKIP_DOCKER=1 evita compose na suíte de testes; não use em implantação.
if [[ "${PDL_SKIP_DOCKER:-0}" != "1" ]] && command -v docker >/dev/null 2>&1 && docker info >/dev/null 2>&1; then
  docker_ready=1
  database_container="$(production_compose ps --all --quiet db 2>/dev/null || true)"

  # O instalador da release roda o deploy logo depois, com --force-recreate e as
  # imagens novas; recriar aqui subiria a versao antiga com o .env novo.
  if [[ "${PDL_DEFER_SERVICE_RECREATE:-0}" == "1" ]]; then
    info "Servicos em execucao serao recriados pelo deploy seguinte."
  else
    for service in backend asgi celery_worker web; do
      if [[ -n "$(production_compose ps --status running --quiet "$service" 2>/dev/null)" ]]; then
        services_to_recreate+=("$service")
      fi
    done

    # A senha do Redis entra pelo command do container; sem recriar, o servico segue
    # exigindo a senha antiga que ninguem mais tem.
    if [[ "$rotate_redis_password" -eq 1 && -n "$(production_compose ps --status running --quiet redis 2>/dev/null)" ]]; then
      services_to_recreate+=("redis")
    fi
  fi

  if [[ "$rotate_db_password" -eq 1 ]]; then
    if [[ -z "$database_container" ]]; then
      info "Preparando o PostgreSQL para sincronizar a nova senha..."
      production_compose up -d db
      database_container="$(production_compose ps --all --quiet db)"
      database_started_for_rotation=1
    fi

    if [[ -z "$(production_compose ps --status running --quiet db 2>/dev/null)" ]]; then
      info "Iniciando o PostgreSQL para rotacionar a senha..."
      production_compose start db
      database_started_for_rotation=1
    fi
    wait_for_database || die "PostgreSQL nao ficou pronto para a rotacao"
    info "Atualizando a senha do role PostgreSQL..."
    alter_database_password "$database_user" "$database_name" "$new_db_password"
    database_password_changed=1
  fi
fi

if [[ "$rotate_db_password" -eq 1 && "$docker_ready" -ne 1 ]]; then
  if [[ "${PDL_SKIP_DOCKER:-0}" == "1" ]]; then
    warn "PDL_SKIP_DOCKER=1: a senha foi gerada só no .env; o PostgreSQL não foi sincronizado"
  else
    die "Docker precisa estar instalado e em execucao para sincronizar DB_PASSWORD"
  fi
fi

set_env_value DEBUG false
set_env_value SECRET_KEY "$new_secret_key"
set_env_value SECRET_KEY_FALLBACKS "$new_secret_fallbacks"
set_env_value SECRET_KEY_ROTATED_AT "$secret_rotated_at"
set_env_value PDL_DATA_ENCRYPTION_KEY "$new_data_key"
set_env_value PDL_DATA_ENCRYPTION_KEY_FALLBACKS "$new_data_fallbacks"
set_env_value PDL_DATA_HMAC_KEY "$new_hmac_key"
set_env_value PDL_DATA_ENCRYPTION_ROTATED_AT "$data_rotated_at"
set_env_value BACKUP_ENCRYPTION_KEY "$new_backup_key"
set_env_value BACKUP_ENCRYPTION_KEY_FALLBACKS "$new_backup_fallbacks"
set_env_value DJANGO_SETTINGS_MODULE core.settings.production
set_env_value ALLOWED_HOSTS "$domain"
set_env_value CORS_ALLOWED_ORIGINS "https://${domain}"
set_env_value CSRF_TRUSTED_ORIGINS "https://${domain}"
set_env_value OPENAPI_DOCS_PUBLIC false

set_env_value DB_NAME "$database_name"
set_env_value DB_USER "$database_user"
set_env_value DB_PASSWORD "$new_db_password"
set_env_value DATABASE_URL "postgres://${database_user}:${new_db_password}@db:5432/${database_name}"
set_env_value REDIS_PASSWORD "$new_redis_password"
set_env_value REDIS_URL "redis://:${new_redis_password}@redis:6379/0"

set_env_value DOMAIN "$domain"
set_env_value APP_BIND_ADDRESS "$bind_address"
set_env_value APP_HTTP_PORT "$http_port"
set_env_value PROJECT_URL "https://${domain}"
set_env_value FRONTEND_URL "https://${domain}"
set_env_value PAYMENT_WEBHOOK_BASE_URL "https://${domain}"
set_env_value WEBAUTHN_RP_ID "$domain"
set_env_value WEBAUTHN_ORIGINS "https://${domain}"
set_env_value VAPID_SUBJECT "mailto:noreply@${domain}"
set_env_value DEFAULT_FROM_EMAIL "noreply@${domain}"

set_env_value GUNICORN_RELOAD false
set_env_value RUN_MIGRATIONS true
set_env_value RUN_COLLECTSTATIC true
set_env_value PAYMENT_ALLOW_MOCK false
set_env_value PAYMENT_MOCK_AUTO_CONFIRM false

if ! grep -Fxq "DENKYNHO_EMBEDDINGS_ENABLED" <<< "$existing_keys"; then
  set_env_value DENKYNHO_EMBEDDINGS_ENABLED false
fi
[[ -n "$denkynho_provider" ]] && set_env_value DENKYNHO_LLM_PROVIDER "$denkynho_provider"
# Ollama local roda no overlay Compose: registre-o para que deploy e atualização o reapliquem.
if [[ "$denkynho_provider" == "ollama" || "$denkynho_provider" == "remote" ]]; then
  kept_overlays=()
  for overlay in $(read_env_value PDL_COMPOSE_OVERLAYS | tr ',' ' '); do
    [[ "$overlay" == "docker-compose.ollama.yml" ]] || kept_overlays+=("$overlay")
  done
  [[ "$denkynho_provider" == "ollama" ]] && kept_overlays+=("docker-compose.ollama.yml")
  if [[ "$denkynho_provider" == "ollama" ]] || env_has_key PDL_COMPOSE_OVERLAYS; then
    set_env_value PDL_COMPOSE_OVERLAYS "${kept_overlays[*]}"
  fi
fi
[[ -n "$denkynho_enabled" ]] && set_env_value DENKYNHO_LLM_ENABLED "$denkynho_enabled"
[[ -n "$denkynho_embeddings" ]] && set_env_value DENKYNHO_EMBEDDINGS_ENABLED "$denkynho_embeddings"
[[ -n "$denkynho_model" ]] && set_env_value DENKYNHO_LLM_MODEL "$denkynho_model"
[[ -n "$denkynho_api_url" ]] && set_env_value DENKYNHO_LLM_API_URL "$denkynho_api_url"
[[ -n "$denkynho_api_key" ]] && set_env_value DENKYNHO_LLM_API_KEY "$denkynho_api_key"
if [[ "$denkynho_provider" == "remote" && -z "$(read_env_value DENKYNHO_LLM_API_KEY)" ]]; then
  warn "DENKYNHO_LLM_API_KEY esta vazia; a API remota pode recusar as chamadas."
fi
chmod 600 "$ENV_FILE"

if [[ ${#services_to_recreate[@]} -gt 0 ]]; then
  info "Recriando servicos que consomem a configuracao..."
  production_compose up -d --no-deps --force-recreate "${services_to_recreate[@]}"
fi

if [[ "$database_started_for_rotation" -eq 1 ]]; then
  production_compose stop db
fi

if [[ "$apply_pending_rotations" -eq 1 ]]; then
  if [[ "$docker_ready" -eq 1 && -n "$(production_compose ps --status running --quiet backend 2>/dev/null)" ]]; then
    info "Aplicando jobs pendentes de rotacao no container backend..."
    production_compose exec -T backend python manage.py apply_secret_rotations ||
      warn "apply_secret_rotations falhou; rode manualmente apos o deploy"
  else
    warn "--apply-pending-rotations: backend nao esta em execucao; rode manage.py apply_secret_rotations depois"
  fi
fi

trap - EXIT
unset current_secret_key current_db_password new_secret_key new_db_password denkynho_api_key
unset current_data_key current_backup_key new_data_key new_backup_key
unset current_secret_fallbacks new_secret_fallbacks current_data_fallbacks new_data_fallbacks
unset current_hmac_key new_hmac_key current_backup_fallbacks new_backup_fallbacks

success "Configuracao de producao salva em $ENV_FILE"
info "Dominio publico: https://${domain}"
info "Destino do proxy reverso: http://${bind_address}:${http_port}"
info "Backup anterior: $backup_path"
if [[ "$rotate_secret_key" -eq 1 ]]; then
  info "SECRET_KEY soft-rotacionada; a anterior esta em SECRET_KEY_FALLBACKS ate --prune-secret-fallbacks."
elif [[ "$rotate_db_password" -eq 1 || "$rotate_redis_password" -eq 1 ]]; then
  info "Segredos rotacionados sem serem exibidos."
else
  info "Segredos fortes existentes foram preservados."
fi
if [[ "$rotate_data_key" -eq 1 ]]; then
  info "Fernet soft-rotacionada. Rode: python manage.py apply_secret_rotations (reencrypt) ou a acao no painel."
fi
if [[ -n "$denkynho_provider" ]]; then
  info "Denkynho: provider=$(read_env_value DENKYNHO_LLM_PROVIDER) enabled=$(read_env_value DENKYNHO_LLM_ENABLED)"
fi
info "Proximo passo: ./setup.sh install --production"
