from __future__ import annotations

import re
import time
from contextlib import contextmanager
from uuid import uuid4

from django.conf import settings
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import SQLAlchemyError

from apps.server.domain.access import same_linked_user
from apps.server.domain.character_creation import INVALID_START, CharacterStart
from apps.server.domain.character_rules import require_offline_character
from apps.server.domain.exceptions import (
    AccountAlreadyLinkedError,
    CharacterServiceUnavailableError,
    GameAccountAlreadyExistsError,
    GameAccountNotFoundError,
    NicknameTakenError,
)
from apps.server.domain.gateways import (
    GameAccount,
    GameCharacter,
    GameItem,
    GameSkill,
    GameStore,
    GameStoreItem,
    ILineageGateway,
    ItemModifiers,
    ModerationCharacter,
    RankingEntry,
    ServerStatus,
)
from apps.server.domain.item_delivery import UNSUPPORTED_MODIFIERS
from apps.server.domain.races import RACES
from apps.server.domain.services import SERVICE_QUERY_NAMES
from apps.server.infrastructure.lineage.catalog import LineageQueryCatalog
from apps.server.infrastructure.lineage.crests import crest_to_png_base64
from apps.server.infrastructure.lineage.item_catalog import (
    get_item_catalog,
    item_display_name,
)
from apps.server.infrastructure.lineage_ssl import lineage_connect_args_from_settings
from apps.server.infrastructure.null_gateway import SocketStatusProbe
from apps.server.infrastructure.passwords import LineagePasswordHasher
from apps.server.infrastructure.read_cache import GAME_STORES_TTL, cached_fetch

MODIFIER_FIELDS = ItemModifiers.__slots__
BIND_RE = re.compile(r"(?<!:):([a-zA-Z_][a-zA-Z0-9_]*)")
UNSTUCK = (83400, 147940, -3404)
ADENA_ID = 57
# Um item não empilhável ocupa uma linha e um ID por unidade; o teto protege o intervalo reservado.
MAX_UNSTACKED_UNITS = 80
# Tables every exchange touches; each dialect adds its delivery queue in exchange_table_engines.
# MySQL/MariaDB: 1142 command denied for the table, 1044 access denied to the database.
DDL_DENIED_CODES = (1142, 1044)
ACCOUNT_COLUMNS = (
    ("email", "VARCHAR(100) NOT NULL DEFAULT ''"),
    ("created_time", "INT NULL DEFAULT NULL"),
    ("linked_uuid", "VARCHAR(36) NULL DEFAULT NULL"),
)


def mysql_error_code(exc: BaseException) -> int | None:
    """Código numérico do servidor MySQL/MariaDB dentro de um erro do SQLAlchemy (ou ``None``)."""
    args = getattr(getattr(exc, "orig", None), "args", ())
    return args[0] if args and isinstance(args[0], int) else None
EXCHANGE_CORE_TABLES = frozenset({"characters", "items", "pdl_exchange_receipts"})


class SqlAlchemyLineageGateway(ILineageGateway):
    """Implementa ILineageGateway usando o catálogo SQL do dialeto selecionado.

    Recebe LineageQueryCatalog no construtor; cria o engine MySQL sob demanda com as
    configurações LINEAGE_DB_*. O SQL fica nos arquivos do catálogo e os valores são passados
    como parâmetros. As transações são independentes do ORM Django; um UnitOfWork do painel não
    desfaz estas gravações.

    O câmbio usa recibos duráveis no banco do jogo e exige tabelas InnoDB. Obtenha a porta pelo
    ServerProvider para respeitar LINEAGE_DB_ENABLED.
    """

    def __init__(
        self,
        queries: LineageQueryCatalog,
        probe: SocketStatusProbe | None = None,
        hasher: LineagePasswordHasher | None = None,
    ) -> None:
        self._sql = queries
        self._probe = probe or SocketStatusProbe()
        self._hasher = hasher or LineagePasswordHasher()
        self._engine: Engine | None = None
        self._checked_columns: bool = False

    def reset_engine(self) -> None:
        """Descarta o pool SQLAlchemy para recriar com as settings atuais (hot-apply L2)."""
        self._checked_columns = False
        if self._engine is not None:
            try:
                self._engine.dispose()
            except Exception:  # noqa: BLE001, S110
                pass
            self._engine = None

    def ensure_columns(self, *, strict: bool = False) -> list[str]:
        """Garante a existência das colunas email, created_time e linked_uuid na tabela accounts.

        Só roda ``ALTER`` nas colunas que faltam. Fora do modo ``strict`` (cadastro, vínculo,
        probe) qualquer falha vira aviso no log. Com ``strict`` (comandos de preparo), o erro
        sobe; um ALTER negado vira ``AccountColumnsPermissionError`` com o SQL para o root.
        """
        from apps.server.domain.exceptions import AccountColumnsPermissionError

        if getattr(self, "_checked_columns", False):
            return []

        added: list[str] = []
        denied: list[str] = []
        try:
            with self._engine_or_create().begin() as conn:
                try:
                    res = conn.execute(text("SELECT * FROM accounts WHERE 1=0"))
                    existing = {col.lower() for col in res.keys()}  # noqa: SIM118
                except Exception:
                    # Se a tabela accounts ainda não existe ou o banco não respondeu, não interrompe
                    if strict:
                        raise
                    return []

                for column, definition in ACCOUNT_COLUMNS:
                    if column in existing:
                        continue
                    statement = f"ALTER TABLE accounts ADD COLUMN {column} {definition}"
                    try:
                        conn.execute(text(statement))
                        added.append(column)
                    except SQLAlchemyError as exc:
                        if mysql_error_code(exc) == 1060 or "duplicate column" in str(exc).lower():
                            continue
                        if mysql_error_code(exc) not in DDL_DENIED_CODES:
                            raise
                        denied.append(statement + ";")
                if denied:
                    raise AccountColumnsPermissionError(details={"alter_sql": denied})

            self._checked_columns = True
        except Exception as exc:
            if strict:
                raise
            import logging
            logging.getLogger(__name__).warning("Não foi possível verificar/adicionar colunas em accounts: %s", exc)

        return added

    def _engine_or_create(self) -> Engine:
        if self._engine is None:
            user = settings.LINEAGE_DB_USER
            password = settings.LINEAGE_DB_PASSWORD
            host = settings.LINEAGE_DB_HOST
            port = settings.LINEAGE_DB_PORT
            name = settings.LINEAGE_DB_NAME
            url = f"mysql+pymysql://{user}:{password}@{host}:{port}/{name}?charset=utf8mb4"
            self._engine = create_engine(
                url,
                pool_size=settings.LINEAGE_DB_POOL_SIZE,
                max_overflow=settings.LINEAGE_DB_MAX_OVERFLOW,
                pool_pre_ping=True,
                connect_args=lineage_connect_args_from_settings(settings),
            )
        return self._engine

    def allows_online_delivery(self) -> bool:
        """Combina a opção administrativa com a capacidade de entrega pela fila do dialeto."""
        return bool(settings.LINEAGE_ALLOW_ONLINE_DELIVERY) and self._sql.has("online_delivery_ready")

    def assert_exchange_ready(self) -> None:
        if not self._sql.has("exchange_table_engines"):
            raise CharacterServiceUnavailableError()
        rows = self._fetch("exchange_table_engines")
        engines = {row["table_name"].lower(): (row["engine"] or "").upper() for row in rows}
        # The dialect lists its delivery queue (items_delayed, webshop_deliveries...) next to
        # the core tables; a table it reports without an engine does not exist.
        required = EXCHANGE_CORE_TABLES | engines.keys()
        pending = sorted(name for name in required if engines.get(name) != "INNODB")
        if pending:
            raise RuntimeError(
                "A integração requer recibos instalados e tabelas InnoDB. Verifique: "
                + ", ".join(f"{name} ({engines.get(name) or 'ausente'})" for name in pending)
            )
        # Catch an outdated receipt schema before a wallet reservation is created.
        self._fetch("exchange_get_receipt", {"receipt": "__readiness_check__"})

    def prepare_exchange_receipts(self) -> bool:
        from apps.server.domain.exceptions import ExchangeReceiptsPermissionError

        context = {}
        if self._sql.has("exchange_receipts_present"):
            context = dict(self._fetch("exchange_receipts_present")[0])
            if int(context.get("present") or 0):
                return False
        try:
            self._execute("exchange_create_receipts")
        except SQLAlchemyError as exc:
            if mysql_error_code(exc) not in DDL_DENIED_CODES:
                raise
            database = context.get("db") or settings.LINEAGE_DB_NAME
            user, _, host = str(context.get("account") or f"{settings.LINEAGE_DB_USER}@%").rpartition("@")
            raise ExchangeReceiptsPermissionError(details={
                "create_sql": self._sql["exchange_create_receipts"] + ";",
                "grant_sql": (
                    f"GRANT SELECT, INSERT, UPDATE, DELETE ON `{database}`.pdl_exchange_receipts "
                    f"TO '{user}'@'{host}';"
                ),
            }) from exc
        return True

    def exchange_coins(self, receipt: str, login: str, char_id: int, item_id: int, quantity: int, direction: str) -> None:
        from common.architecture.exceptions import ValidationDomainError

        if direction not in ("to_game", "from_game") or quantity < 1:
            raise ValidationDomainError("Transferência inválida.")
        self.assert_exchange_ready()
        params = {"receipt": receipt, "order_id": f"pdl:exchange:{receipt}", "login": login, "char_id": char_id,
                  "item_id": item_id, "qty": quantity, "owner_id": char_id, "enchant": 0}
        rejection = None
        with self._engine_or_create().begin() as connection:
            def execute(name, values=None):
                return connection.execute(text(self._sql[name]), values or params)

            execute("exchange_insert_receipt")
            receipt_row = execute("exchange_get_receipt").mappings().one()
            if receipt_row["completed"] == 1:
                return
            if receipt_row["completed"] == -1:
                rejection = receipt_row["error"] or "Transferência rejeitada."
            else:
                try:
                    # A business rejection rolls back all item changes, but its
                    # terminal receipt is committed. Concurrent retries must not
                    # apply a transfer that the wallet has already refunded.
                    with connection.begin_nested():
                        char = execute("exchange_character").mappings().first()
                        if not char or (char["online"] and not (direction == "to_game" and self.allows_online_delivery())):
                            raise ValidationDomainError("Personagem não pertence à conta ou está online.")
                        if direction == "to_game":
                            if char["online"]:
                                execute("online_delivery_ready")
                            params["name"] = char["name"]
                            execute("deposit_item", dict(params, **ItemModifiers().as_dict()))
                        else:
                            stacks = list(execute("exchange_stacks").mappings())
                            if sum(int(s["quantity"]) for s in stacks) < quantity:
                                raise ValidationDomainError("Moedas insuficientes no personagem.")
                            remaining = quantity
                            for stack in stacks:
                                take = min(remaining, int(stack["quantity"]))
                                values = dict(params, stack_id=stack["stack_id"], qty=take)
                                if execute("exchange_decrement", values).rowcount != 1:
                                    raise ValidationDomainError("O inventário mudou. Tente novamente.")
                                execute("exchange_delete_empty", values)
                                remaining -= take
                                if remaining == 0:
                                    break
                        execute("exchange_complete_receipt")
                except ValidationDomainError as exc:
                    rejection = str(exc)[:300]
                    execute("exchange_reject_receipt", dict(params, error=rejection))
        if rejection:
            raise ValidationDomainError(rejection)

    def cancel_exchange(self, receipt: str, reason: str) -> str:
        self.assert_exchange_ready()
        params = {"receipt": receipt, "error": reason[:300]}
        # Same receipt row lock as exchange_coins: either the transfer already committed
        # (it must be reconciled) or the receipt becomes terminal before any retry applies it.
        with self._engine_or_create().begin() as connection:
            def execute(name):
                return connection.execute(text(self._sql[name]), params)

            execute("exchange_insert_receipt")
            row = execute("exchange_get_receipt").mappings().one()
            if row["completed"] == 1:
                return "completed"
            if row["completed"] != -1:
                execute("exchange_reject_receipt")
        return "rejected"

    def _bind(self, sql: str, params: dict | None) -> dict:
        needed = set(BIND_RE.findall(sql))
        source = params or {}
        return {key: source[key] for key in needed if key in source}

    def _fetch(self, name: str, params: dict | None = None) -> list[dict]:
        sql = self._sql[name]
        with self._engine_or_create().connect() as connection:
            result = connection.execute(text(sql), self._bind(sql, params))
            return [dict(row._mapping) for row in result]

    def _execute(self, name: str, params: dict | None = None) -> int:
        sql = self._sql[name]
        with self._engine_or_create().begin() as connection:
            result = connection.execute(text(sql), self._bind(sql, params))
            return int(result.rowcount or 0)

    def _ranking(self, name: str, limit: int) -> list[RankingEntry]:
        rows = self._fetch(name, {"limit": limit})
        entries: list[RankingEntry] = []
        for index, row in enumerate(rows):
            extra = {
                key: value
                for key, value in row.items()
                if key not in ("name", "value") and isinstance(value, (str, int, float, bool, type(None)))
            }
            entries.append(RankingEntry(index + 1, row["name"], int(row["value"] or 0), extra))
        return entries

    def _character(self, row: dict) -> GameCharacter:
        race_id = row.get("race")
        return GameCharacter(
            char_id=int(row["char_id"]),
            name=row["name"],
            level=int(row["level"] or 0),
            online=bool(row["online"]),
            sex=int(row["sex"] or 0),
            pvp=int(row.get("pvp") or 0),
            pk=int(row.get("pk") or 0),
            class_id=int(row.get("class_id") or 0),
            title=str(row.get("title") or "").strip(),
            clan_name=str(row.get("clan_name") or "").strip(),
            is_clan_leader=bool(int(row.get("is_clan_leader") or 0)),
            karma=int(row.get("karma") or 0),
            adena=int(row.get("adena") or 0),
            online_time=int(row.get("online_time") or 0),
            last_access=int(row.get("last_access") or 0),
            clan_id=int(row.get("clan_id") or 0),
            ally_id=int(row.get("ally_id") or 0),
            ally_name=str(row.get("ally_name") or "").strip(),
            clan_crest_base64=crest_to_png_base64(row.get("clan_crest"), "clan"),
            ally_crest_base64=crest_to_png_base64(row.get("ally_crest"), "ally"),
            hair_style=int(row.get("hair_style") or 0),
            hair_color=int(row.get("hair_color") or 0),
            face=int(row.get("face") or 0),
            race=RACES[race_id] if isinstance(race_id, int) and 0 <= race_id < len(RACES) else None,
        )

    def get_status(self) -> ServerStatus:
        timeout = float(settings.SERVER_STATUS_TIMEOUT)
        host = settings.GAME_SERVER_IP
        game_online = self._probe.is_open(host, int(settings.GAME_SERVER_PORT), timeout)
        login_online = self._probe.is_open(host, int(settings.LOGIN_SERVER_PORT), timeout)
        players = 0
        try:
            rows = self._fetch("players_online")
            players = int(rows[0]["total"]) if rows else 0
        except (SQLAlchemyError, OSError, KeyError, TypeError, ValueError, IndexError):
            players = 0
        factor = float(settings.FAKE_PLAYERS_FACTOR or 1)
        players = max(int(settings.FAKE_PLAYERS_MIN), int(players * factor))
        if settings.FAKE_PLAYERS_MAX:
            players = min(players, int(settings.FAKE_PLAYERS_MAX))
        return ServerStatus(game_online=game_online, login_online=login_online, players_online=players)

    def get_top_pvp(self, limit: int = 10) -> list[RankingEntry]:
        return self._ranking("top_pvp", limit)

    def get_top_pk(self, limit: int = 10) -> list[RankingEntry]:
        return self._ranking("top_pk", limit)

    def get_top_level(self, limit: int = 10) -> list[RankingEntry]:
        return self._ranking("top_level", limit)

    def get_top_online(self, limit: int = 10) -> list[RankingEntry]:
        return self._ranking("top_online", limit)

    def get_top_clans(self, limit: int = 10) -> list[RankingEntry]:
        return self._ranking("top_clans", limit)

    def get_top_adena(self, limit: int = 10) -> list[RankingEntry]:
        return self._ranking("top_adena", limit)

    def _account_from_row(self, row: dict) -> GameAccount:
        linked = str(row["linked_uuid"]).strip() if row.get("linked_uuid") else None
        return GameAccount(login=row["login"], email=row.get("email") or "", linked_user_id=linked or None)

    def get_account(self, login: str) -> GameAccount | None:
        self.ensure_columns()
        rows = self._fetch("get_account", {"login": login})
        return self._account_from_row(rows[0]) if rows else None

    def find_accounts_by_email(self, email: str) -> list[GameAccount]:
        self.ensure_columns()
        return [self._account_from_row(row) for row in self._fetch("find_accounts_by_email", {"email": email})]

    def get_account_by_login_and_email(self, login: str, email: str) -> GameAccount | None:
        self.ensure_columns()
        rows = self._fetch("get_account_by_login_and_email", {"login": login, "email": email})
        return self._account_from_row(rows[0]) if rows else None

    def register_account(self, login: str, password: str, email: str) -> GameAccount:
        self.ensure_columns()
        if self.get_account(login):
            raise GameAccountAlreadyExistsError()
        self._execute(
            "register_account",
            {
                "login": login,
                "password": self._hasher.hash(password),
                "email": email,
                "created_time": int(time.time()),
            },
        )
        account = self.get_account(login)
        if account is None:
            raise GameAccountNotFoundError()
        return account

    def validate_credentials(self, login: str, password: str) -> bool:
        rows = self._fetch("get_account_password", {"login": login})
        if not rows:
            return False
        return self._hasher.verify(password, rows[0]["password"])

    def link_account(self, login: str, user_id: str) -> GameAccount:
        account = self.get_account(login)
        if account is None:
            raise GameAccountNotFoundError()
        if account.linked_user_id and not same_linked_user(account.linked_user_id, user_id):
            raise AccountAlreadyLinkedError()
        self._execute("link_account", {"uuid": user_id, "login": login})
        updated = self.get_account(login)
        if updated is None:
            raise GameAccountNotFoundError()
        return updated

    def unlink_account(self, login: str, user_id: str) -> None:
        account = self.get_account(login)
        if account is None or not same_linked_user(account.linked_user_id, user_id):
            raise GameAccountNotFoundError()
        self._execute("unlink_account", {"login": login})

    def clear_account_link(self, login: str) -> GameAccount:
        account = self.get_account(login)
        if account is None:
            raise GameAccountNotFoundError()
        if account.linked_user_id:
            self._execute("unlink_account", {"login": login})
        updated = self.get_account(login)
        if updated is None:
            raise GameAccountNotFoundError()
        return updated

    def update_account_password(self, login: str, password: str) -> None:
        if self.get_account(login) is None:
            raise GameAccountNotFoundError()
        self._execute("update_account_password", {"password": self._hasher.hash(password), "login": login})

    def list_characters(self, login: str) -> list[GameCharacter]:
        return [self._character(row) for row in self._fetch("list_characters", {"login": login})]

    def get_character(self, login: str, char_id: int) -> GameCharacter | None:
        rows = self._fetch("get_character", {"login": login, "char_id": char_id})
        return self._character(rows[0]) if rows else None

    def chronicle(self) -> str:
        """Retorna a crônica declarada pelo catálogo SQL ativo."""
        return self._sql.chronicle

    def _reserved_ids_configured(self) -> bool:
        return 268435456 <= settings.LINEAGE_CREATION_ID_MIN <= settings.LINEAGE_CREATION_ID_MAX <= 2147483647

    def character_creation_available(self) -> bool:
        """Verifica se o catálogo tem consultas de criação e o intervalo exigido."""
        if not all(self._sql.has(query) for query in (
            "creation_lock", "creation_unlock", "creation_storage", "insert_character", "insert_initial_item",
        )):
            return False
        if self._sql.has("creation_reserved_next_id"):
            return self._reserved_ids_configured()
        return self._sql.has("creation_next_id")

    def create_character(
        self,
        login: str,
        name: str,
        race: int,
        class_id: int,
        sex: int,
        hair_style: int = 0,
        hair_color: int = 0,
        face: int = 0,
        start: CharacterStart | None = None,
    ) -> GameCharacter:
        if not self.character_creation_available():
            raise CharacterServiceUnavailableError()
        start = start or CharacterStart()
        reserved = self._sql.has("creation_reserved_next_id")
        expected_tables = {"characters", "items"}
        required_binds = {"insert_character": {"title", "x", "y", "z"}}
        if self._sql.has("insert_character_subclass"):
            required_binds["insert_character_subclass"] = {"level", "xp", "sp"}
            expected_tables.add("character_subclasses")
        else:
            required_binds["insert_character"].update({"level", "xp", "sp"})
        if reserved and any(not -8388608 <= coord <= 8388607 for coord in (start.x, start.y, start.z)):
            from common.architecture.exceptions import ValidationDomainError

            raise ValidationDomainError(INVALID_START)
        for query, binds in required_binds.items():
            if not self._sql.has(query) or not binds.issubset(BIND_RE.findall(self._sql[query])):
                raise CharacterServiceUnavailableError()
        # Named lock serializes panel allocations; it is scoped to this same connection.
        with self._engine_or_create().connect() as connection:
            acquired = connection.execute(text(self._sql["creation_lock"])).scalar()
            connection.commit()
            if acquired != 1:
                raise CharacterServiceUnavailableError()
            try:
                with connection.begin():
                    storage = connection.execute(text(self._sql["creation_storage"])).mappings().all()
                    if {row["table_name"].lower() for row in storage if str(row["engine"]).upper() == "INNODB"} != expected_tables:
                        raise CharacterServiceUnavailableError()
                    if connection.execute(text(self._sql["nickname_exists"]), {"name": name}).scalar():
                        raise NicknameTakenError()
                    count = connection.execute(text(self._sql["count_characters"]), {"login": login}).scalar()
                    if int(count or 0) >= 7:
                        from apps.server.domain.exceptions import (
                            CharacterLimitReachedError,
                        )
                        raise CharacterLimitReachedError()
                    if reserved:
                        first_id, last_id = settings.LINEAGE_CREATION_ID_MIN, settings.LINEAGE_CREATION_ID_MAX
                        new_id = int(connection.execute(
                            text(self._sql["creation_reserved_next_id"]), {"first_id": first_id, "last_id": last_id},
                        ).scalar())
                        if new_id + len(start.items) > last_id:
                            raise CharacterServiceUnavailableError()
                    else:
                        new_id = int(connection.execute(text(self._sql["creation_next_id"])).scalar())
                    params = {
                        "char_id": new_id, "login": login, "name": name, "sex": sex, "race": race,
                        "class_id": class_id, "hair_style": hair_style, "hair_color": hair_color, "face": face,
                        "level": start.level, "xp": start.xp, "sp": start.sp, "title": start.title,
                        "x": start.x, "y": start.y, "z": start.z,
                    }
                    connection.execute(text(self._sql["insert_character"]), params)
                    if "character_subclasses" in expected_tables:
                        connection.execute(text(self._sql["insert_character_subclass"]), params)
                    for index, item in enumerate(start.items, 1):
                        connection.execute(text(self._sql["insert_initial_item"]), {
                            "object_id": new_id + index, "owner_id": new_id, "item_id": item.item_id,
                            "quantity": item.quantity, "enchant": item.enchant,
                            "location": "PAPERDOLL" if item.slot is not None else "INVENTORY",
                            "slot": item.slot if item.slot is not None else 0,
                        })
            finally:
                connection.execute(text(self._sql["creation_unlock"]))
                connection.commit()
        return GameCharacter(
            char_id=new_id, name=name, level=start.level, online=False, sex=sex,
            class_id=class_id, hair_style=hair_style, hair_color=hair_color, face=face, title=start.title,
            adena=sum(item.quantity for item in start.items if item.item_id == 57 and item.slot is None),
            race=RACES[race] if 0 <= race < len(RACES) else None,
        )

    def _game_item(self, row, slot: int | None = None) -> GameItem:
        item_id = int(row["item_id"])
        location = row.get("location")
        return GameItem(
            item_id=item_id,
            name=item_display_name(item_id),
            quantity=int(row["quantity"] or 1),
            enchant=int(row["enchant"] or 0),
            slot=slot,
            location=str(location).upper() if location else None,
            modifiers=ItemModifiers.from_mapping(row),
        )

    def list_character_items(self, char_id: int) -> list[GameItem]:
        rows = self._fetch("list_character_items", {"char_id": char_id})
        return [self._game_item(row) for row in rows]

    def list_character_equipment(self, char_id: int) -> list[GameItem]:
        if not self._sql.has("list_character_equipment") and not self._sql.has("list_character_equipment_fallback"):
            return []
        rows = self._fetch_with_fallback(
            "list_character_equipment",
            "list_character_equipment_fallback",
            {"char_id": char_id},
        )
        return [
            self._game_item(row, slot=int(row["slot"]) if row.get("slot") is not None else None)
            for row in rows
        ]

    def list_character_skills(self, char_id: int) -> list[GameSkill]:
        if not self._sql.has("list_character_skills"):
            return []
        rows = self._fetch("list_character_skills", {"char_id": char_id})
        return [
            GameSkill(
                skill_id=int(row["skill_id"]),
                level=int(row["level"] or 1),
                class_index=int(row["class_index"] or 0),
                class_id=int(row["class_id"]) if row.get("class_id") is not None else None,
            )
            for row in rows
        ]

    def withdraw_item(
        self, char_id: int, item_id: int, quantity: int, enchant: int, login: str,
        modifiers: ItemModifiers | None = None,
    ) -> GameItem:
        from common.architecture.exceptions import ValidationDomainError

        modifiers = modifiers or ItemModifiers()

        if quantity < 1 or enchant < 0:
            raise ValidationDomainError("Quantidade inválida.")
        params = {"char_id": char_id, "item_id": item_id, "enchant": enchant, "login": login}
        # One game transaction: the exact stacks (template + enchant) are locked, each
        # decrement must hit its row, and any mismatch rolls every stack back.
        with self._engine_or_create().begin() as connection:
            def execute(name: str, values: dict):
                sql = self._sql[name]
                return connection.execute(text(sql), self._bind(sql, values))

            char = execute("withdraw_character", params).mappings().first()
            if not char or char["online"]:
                raise ValidationDomainError("Personagem não pertence à conta ou está online.")
            # Dialects without modifier columns read as zero: only plain items match there.
            stacks = [
                stack for stack in execute("withdraw_stacks", params).mappings()
                if ItemModifiers.from_mapping(stack) == modifiers
            ]
            if sum(int(stack["quantity"] or 0) for stack in stacks) < quantity:
                raise ValidationDomainError("Quantidade insuficiente no personagem.")
            remaining = quantity
            for stack in stacks:
                take = min(remaining, int(stack["quantity"] or 0))
                if take <= 0:
                    continue
                values = dict(params, stack_id=stack["stack_id"], qty=take)
                if execute("withdraw_decrement", values).rowcount != 1:
                    raise ValidationDomainError("O inventário mudou. Tente novamente.")
                if execute("withdraw_delete_empty", values).rowcount and not modifiers.is_empty:
                    for name in ("withdraw_delete_augment", "withdraw_delete_elements"):
                        if self._sql.has(name):
                            execute(name, values)
                remaining -= take
                if remaining == 0:
                    break
        return GameItem(item_id, item_display_name(item_id), quantity, enchant, modifiers=modifiers)

    def delivery_modifier_fields(self) -> tuple[str, ...]:
        binds = set(BIND_RE.findall(self._sql["deposit_item"])) if self._sql.has("deposit_item") else set()
        return tuple(name for name in MODIFIER_FIELDS if name in binds)

    def deposit_item(
        self, char_name: str, item_id: int, quantity: int, enchant: int, delivery_id: str = "",
        modifiers: ItemModifiers | None = None,
    ) -> None:
        from common.architecture.exceptions import ValidationDomainError

        modifiers = modifiers or ItemModifiers()
        if quantity < 1 or enchant < 0 or any(value < 0 for value in modifiers.as_dict().values()):
            raise ValidationDomainError("Quantidade inválida.")
        if not self._sql.has("deposit_item"):
            raise CharacterServiceUnavailableError()
        if modifiers.nonzero().keys() - set(self.delivery_modifier_fields()):
            raise ValidationDomainError(UNSUPPORTED_MODIFIERS)
        params = {
            "name": char_name, "item_id": item_id, "qty": quantity, "enchant": enchant,
            "order_id": f"pdl:{delivery_id or uuid4()}", **modifiers.as_dict(),
        }
        # A gravação direta só é segura com IDs que o gameserver não usa e não grava modificadores.
        # Sem o intervalo, ou com augment e atributos, a entrega vai pela fila.
        if self._sql.has("deposit_direct") and self._reserved_ids_configured() and modifiers.is_empty:
            with self._object_id_lock() as connection, connection.begin():
                self._deliver(connection, params, direct=True)
        else:
            with self._engine_or_create().begin() as connection:
                self._deliver(connection, params, direct=False)

    def _deliver(self, connection, params: dict, *, direct: bool) -> None:
        """Entrega na transação aberta: online pela fila; offline direto quando ``direct``."""
        from apps.server.domain.exceptions import CharacterOfflineRequiredError

        def execute(name: str, values: dict | None = None):
            sql = self._sql[name]
            return connection.execute(text(sql), self._bind(sql, values))

        rows = execute("delivery_character", params).mappings().all()
        if not rows:
            raise GameAccountNotFoundError("Personagem não encontrado.")
        params = dict(params, owner_id=int(rows[0]["char_id"]))
        online = bool(rows[0]["online"])
        if online and not self.allows_online_delivery():
            raise CharacterOfflineRequiredError()
        if not online and direct and self._deposit_direct(execute, params):
            return
        # Sem a fila no banco do jogo nada é gravado; online ainda pode receber quando sair do jogo.
        if self._sql.has("deposit_storage") and execute("deposit_storage").first() is None:
            if any(params[name] for name in MODIFIER_FIELDS):
                from common.architecture.exceptions import ValidationDomainError

                raise ValidationDomainError(UNSUPPORTED_MODIFIERS)
            raise CharacterOfflineRequiredError() if online else CharacterServiceUnavailableError()
        if online:
            execute("online_delivery_ready")
        execute("deposit_item", params)

    @contextmanager
    def _object_id_lock(self):
        """Conexão com a trava nomeada da criação de personagens, que serializa a alocação de IDs."""
        with self._engine_or_create().connect() as connection:
            acquired = connection.execute(text(self._sql["creation_lock"])).scalar()
            connection.commit()
            if acquired != 1:
                raise CharacterServiceUnavailableError()
            try:
                yield connection
            finally:
                # A entrega já pode estar confirmada: uma falha aqui não pode virar erro, senão o
                # painel desfaz a baixa e o item fica nos dois lados. Encerrar a conexão solta a trava.
                try:
                    connection.execute(text(self._sql["creation_unlock"]))
                    connection.commit()
                except SQLAlchemyError:
                    connection.invalidate()

    def _deposit_direct(self, execute, params: dict) -> bool:
        """Grava em ``items`` com o personagem offline; False quando a entrega deve ir pela fila."""
        storage = execute("creation_storage").mappings().all()
        innodb = {row["table_name"].lower() for row in storage if str(row["engine"]).upper() == "INNODB"}
        if not {"characters", "items"} <= innodb:
            return False
        stackable = params["enchant"] == 0 and self._stacks_in_game(execute, params["item_id"])
        if stackable:
            stack = execute("deposit_stack", params).mappings().first()
            if stack is not None:
                values = dict(params, stack_id=stack["stack_id"])
                return execute("deposit_increment", values).rowcount == 1
        rows = 1 if stackable else params["qty"]
        if rows > MAX_UNSTACKED_UNITS:
            return False
        first_id, last_id = settings.LINEAGE_CREATION_ID_MIN, settings.LINEAGE_CREATION_ID_MAX
        new_id = int(execute("creation_reserved_next_id", {"first_id": first_id, "last_id": last_id}).scalar())
        if new_id + rows - 1 > last_id:
            return False
        for offset in range(rows):
            execute("deposit_direct", dict(
                params, object_id=new_id + offset, qty=params["qty"] if stackable else 1,
            ))
        return True

    def _stacks_in_game(self, execute, item_id: int) -> bool:
        """Só empilha com prova: o catálogo XML não declara se o item é empilhável.

        Adena empilha; arma, armadura e joia nunca. Nos demais, uma pilha maior que um no banco
        do jogo é a evidência. Sem ela, cada unidade vira uma linha própria, válida nos dois casos.
        """
        if item_id == ADENA_ID:
            return True
        item = get_item_catalog().get(item_id)
        if item is not None and item.category != "COMUM":
            return False
        return execute("deposit_stack_evidence", {"item_id": item_id}).first() is not None

    def nickname_exists(self, name: str) -> bool:
        return bool(self._fetch("nickname_exists", {"name": name}))

    def change_nickname(self, login: str, char_id: int, name: str) -> None:
        char = self._require_offline(login, char_id)
        if self.nickname_exists(name):
            raise NicknameTakenError()
        self._execute("change_nickname", {"name": name, "cid": char.char_id, "login": login})

    def change_sex(self, login: str, char_id: int, sex: int) -> None:
        char = self._require_offline(login, char_id)
        self._execute("change_sex", {"sex": sex, "cid": char.char_id, "login": login})

    def unstuck(self, login: str, char_id: int, location: dict[str, int] | None = None) -> None:
        char = self._require_offline(login, char_id)
        x, y, z = (location["x"], location["y"], location["z"]) if location else UNSTUCK
        self._execute("unstuck", {"x": x, "y": y, "z": z, "cid": char.char_id, "login": login})

    def supports(self, capability: str) -> bool:
        if capability == "MODERATION":
            return all(
                self._sql.has(name)
                for name in (
                    "search_moderation_characters",
                    "count_moderation_characters",
                    "get_moderation_character",
                    "set_account_access_level",
                    "kick_character",
                    "unstuck",
                )
            )
        query_name = SERVICE_QUERY_NAMES.get(capability)
        if query_name is None:
            return False
        if capability == "LINK_SLOT":
            return True
        if capability == "GAME_STORES":
            return self._sql.has("list_private_stores") or self._sql.has("list_private_stores_fallback")
        return self._sql.has(query_name)

    def search_moderation_characters(
        self,
        *,
        like: str,
        online_filter: int,
        banned_filter: int,
        limit: int,
        offset: int,
    ) -> list[ModerationCharacter]:
        self.ensure_columns()
        rows = self._fetch(
            "search_moderation_characters",
            {
                "like": like,
                "online_filter": online_filter,
                "banned_filter": banned_filter,
                "limit": limit,
                "offset": offset,
            },
        )
        return [self._moderation_character(row) for row in rows]

    def count_moderation_characters(
        self,
        *,
        like: str,
        online_filter: int,
        banned_filter: int,
    ) -> int:
        self.ensure_columns()
        rows = self._fetch(
            "count_moderation_characters",
            {"like": like, "online_filter": online_filter, "banned_filter": banned_filter},
        )
        return int(rows[0]["total"]) if rows else 0

    def get_moderation_character(self, char_id: int) -> ModerationCharacter | None:
        self.ensure_columns()
        rows = self._fetch("get_moderation_character", {"char_id": char_id})
        return self._moderation_character(rows[0]) if rows else None

    def set_account_access_level(self, login: str, level: int) -> None:
        if self.get_account(login) is None:
            raise GameAccountNotFoundError()
        self._execute("set_account_access_level", {"login": login, "level": level})

    def kick_character(self, login: str, char_id: int) -> None:
        if self.get_moderation_character(char_id) is None:
            raise GameAccountNotFoundError("Personagem não encontrado.")
        self._execute("kick_character", {"cid": char_id, "login": login})

    def move_character(self, login: str, char_id: int, x: int, y: int, z: int) -> None:
        if self.get_moderation_character(char_id) is None:
            raise GameAccountNotFoundError("Personagem não encontrado.")
        self._execute("unstuck", {"x": x, "y": y, "z": z, "cid": char_id, "login": login})

    def _moderation_character(self, row: dict) -> ModerationCharacter:
        linked = str(row["linked_uuid"]).strip() if row.get("linked_uuid") else None
        return ModerationCharacter(
            char_id=int(row["char_id"]),
            name=str(row.get("name") or ""),
            login=str(row.get("login") or ""),
            email=str(row.get("email") or ""),
            level=int(row.get("level") or 0),
            online=bool(row.get("online")),
            sex=int(row.get("sex") or 0),
            class_id=int(row.get("class_id") or 0),
            title=str(row.get("title") or "").strip(),
            clan_name=str(row.get("clan_name") or "").strip(),
            pvp=int(row.get("pvp") or 0),
            pk=int(row.get("pk") or 0),
            karma=int(row.get("karma") or 0),
            online_time=int(row.get("online_time") or 0),
            last_access=int(row.get("last_access") or 0),
            account_access=int(row.get("account_access") or 0),
            char_access=int(row.get("char_access") or 0),
            x=int(row.get("x") or 0),
            y=int(row.get("y") or 0),
            z=int(row.get("z") or 0),
            linked_user_id=linked or None,
        )

    def teleport(self, login: str, char_id: int, x: int, y: int, z: int) -> None:
        char = self._require_offline(login, char_id)
        self._execute("unstuck", {"x": x, "y": y, "z": z, "cid": char.char_id, "login": login})

    def change_appearance(
        self, login: str, char_id: int, hair_style: int, hair_color: int, face: int
    ) -> None:
        if not self._sql.has("change_appearance"):
            raise CharacterServiceUnavailableError()
        char = self._require_offline(login, char_id)
        self._execute(
            "change_appearance",
            {
                "hair_style": hair_style,
                "hair_color": hair_color,
                "face": face,
                "cid": char.char_id,
                "login": login,
            },
        )

    def clear_karma(self, login: str, char_id: int) -> None:
        if not self._sql.has("clear_karma"):
            raise CharacterServiceUnavailableError()
        char = self._require_offline(login, char_id)
        self._execute("clear_karma", {"cid": char.char_id, "login": login})

    def clear_pk(self, login: str, char_id: int) -> None:
        if not self._sql.has("clear_pk"):
            raise CharacterServiceUnavailableError()
        char = self._require_offline(login, char_id)
        self._execute("clear_pk", {"cid": char.char_id, "login": login})

    def _fetch_with_fallback(
        self, primary_name: str, fallback_name: str, params: dict | None = None
    ) -> list[dict]:
        variant_attr = f"_schema_variant_{primary_name}"
        active = getattr(self, variant_attr, None)
        if active == "fallback" and self._sql.has(fallback_name):
            return self._fetch(fallback_name, params)

        if self._sql.has(primary_name):
            try:
                rows = self._fetch(primary_name, params)
                setattr(self, variant_attr, "primary")
                return rows
            except SQLAlchemyError:
                if self._sql.has(fallback_name):
                    rows = self._fetch(fallback_name, params)
                    setattr(self, variant_attr, "fallback")
                    return rows
                raise
        elif self._sql.has(fallback_name):
            return self._fetch(fallback_name, params)
        return []

    def _fetch_store_rows(self, primary_name: str, fallback_name: str) -> list[dict]:
        return self._fetch_with_fallback(primary_name, fallback_name)

    def list_private_stores(self) -> list[GameStore]:
        if not self._sql.has("list_private_stores") and not self._sql.has("list_private_stores_fallback"):
            return []
        try:
            rows = cached_fetch(
                f"lineage:game-stores:list:{self._sql.dialect}",
                lambda: self._fetch_store_rows("list_private_stores", "list_private_stores_fallback"),
                GAME_STORES_TTL,
            )
        except SQLAlchemyError as exc:
            raise CharacterServiceUnavailableError() from exc
        stores = []
        for row in rows:
            stores.append(
                GameStore(
                    char_id=int(row.get("char_id") or 0),
                    name=str(row.get("name") or ""),
                    store_type=int(row.get("store_type") or 1),
                    title=str(row.get("title") or ""),
                    x=int(row.get("x") or 0),
                    y=int(row.get("y") or 0),
                    z=int(row.get("z") or 0),
                    clan_name=str(row.get("clan_name") or ""),
                    sex=int(row.get("sex") or 0),
                    class_id=int(row.get("class_id") or 0),
                )
            )
        return stores

    def list_private_store_items(self) -> list[GameStoreItem]:
        if not self._sql.has("list_private_store_items") and not self._sql.has("list_private_store_items_fallback"):
            return []
        try:
            rows = cached_fetch(
                f"lineage:game-stores:items:{self._sql.dialect}",
                lambda: self._fetch_store_rows("list_private_store_items", "list_private_store_items_fallback"),
                GAME_STORES_TTL,
            )
        except SQLAlchemyError as exc:
            raise CharacterServiceUnavailableError() from exc
        items = []
        for row in rows:
            items.append(
                GameStoreItem(
                    item_id=int(row.get("item_id") or 0),
                    quantity=int(row.get("quantity") or 0),
                    price=int(row.get("price") or 0),
                    enchant=int(row.get("enchant") or 0),
                    char_id=int(row.get("char_id") or 0),
                )
            )
        return items

    def count_characters(self, login: str) -> int:
        rows = self._fetch("count_characters", {"login": login})
        return int(rows[0]["total"]) if rows else 0

    def verify_character_ownership(self, char_id: int, account: str) -> bool:
        rows = self._fetch("verify_character_ownership", {"char_id": char_id, "login": account})
        return bool(rows and int(rows[0]["total"] or 0) > 0)

    def transfer_character(self, char_id: int, new_account: str, *, from_account: str) -> None:
        updated = self._execute(
            "transfer_character",
            {"acc": new_account, "cid": char_id, "from_acc": from_account},
        )
        if updated != 1:
            raise GameAccountNotFoundError("Não foi possível transferir o personagem.")

    def observe_items(self) -> dict:
        # All reads share one MySQL snapshot; this path cannot mutate game data.
        result = {}
        with self._engine_or_create().connect() as connection:
            connection.exec_driver_sql("START TRANSACTION WITH CONSISTENT SNAPSHOT, READ ONLY")
            for key, name in (("items", "monitor_items"), ("details", "monitor_details"),
                              ("characters", "monitor_characters")):
                sql = self._sql[name]
                if not sql.lstrip().upper().startswith("SELECT"):
                    raise ValueError("Item observation requires SELECT statements.")
                rows = connection.execute(text(sql), {"row_limit": 100001}).mappings().all()
                if len(rows) > 100000:
                    raise ValueError("O limite seguro de grupos de itens foi excedido; captura cancelada.")
                result[key] = [dict(row) for row in rows]
        return result

    def query(self, name: str, params: dict | None = None) -> list[dict]:
        if not self._sql.has(name):
            return []
        return self._fetch(name, params)

    def _require_offline(self, login: str, char_id: int) -> GameCharacter:
        return require_offline_character(self.get_character(login, char_id))
