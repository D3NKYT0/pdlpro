from __future__ import annotations

import socket
import time
from dataclasses import replace

from django.conf import settings

from apps.server.domain.access import same_linked_user
from apps.server.domain.character_creation import CharacterStart
from apps.server.domain.character_rules import require_offline_character
from apps.server.domain.exceptions import (
    AccountAlreadyLinkedError,
    GameAccountAlreadyExistsError,
    GameAccountNotFoundError,
    NicknameTakenError,
)
from apps.server.domain.gateways import (
    NO_MODIFIERS,
    GameAccount,
    GameCharacter,
    GameItem,
    GameSkill,
    GameStore,
    GameStoreItem,
    ILineageGateway,
    ModerationCharacter,
    RankingEntry,
    ServerStatus,
)
from apps.server.domain.services import SERVICE_CAPABILITIES
from apps.server.infrastructure.lineage.item_catalog import item_display_name
from apps.server.infrastructure.passwords import LineagePasswordHasher


class SocketStatusProbe:
    """Testa a abertura de uma conexão TCP com host, porta e timeout em segundos.

    Retorna False para OSError. Uma conexão aceita indica disponibilidade da porta, sem validar
    o protocolo do jogo nem contar jogadores conectados.
    """

    def is_open(self, host: str, port: int, timeout: float) -> bool:
        try:
            with socket.create_connection((host, port), timeout=timeout):
                return True
        except OSError:
            return False


class NullLineageGateway(ILineageGateway):
    """Implementação em memória de ILineageGateway para desenvolvimento e testes.

    ServerProvider a seleciona quando LINEAGE_DB_ENABLED está desabilitado. Contas, personagens
    e itens vivem somente nesta instância; ``seed_character`` prepara cenários de teste.
    Rankings e consultas nomeadas retornam listas vazias, enquanto o status ainda testa portas
    TCP. Operações opcionais, como câmbio durável e observação de itens, permanecem
    indisponíveis.
    """

    def __init__(
        self,
        probe: SocketStatusProbe | None = None,
        hasher: LineagePasswordHasher | None = None,
    ) -> None:
        self._probe = probe or SocketStatusProbe()
        self._hasher = hasher or LineagePasswordHasher()
        self._accounts: dict[str, dict] = {}
        self._characters: dict[str, list[GameCharacter]] = {}
        self._items: dict[int, list[GameItem]] = {}
        self._skills: dict[int, list[GameSkill]] = {}
        self._stores: list[GameStore] = []
        self._store_items: list[GameStoreItem] = []
        self._char_coords: dict[int, tuple[int, int, int]] = {}
        self._next_char_id = 1

    def get_status(self) -> ServerStatus:
        timeout = float(getattr(settings, "SERVER_STATUS_TIMEOUT", 2))
        host = getattr(settings, "GAME_SERVER_IP", "127.0.0.1")
        game_online = self._probe.is_open(host, int(getattr(settings, "GAME_SERVER_PORT", 7777)), timeout)
        login_online = self._probe.is_open(host, int(getattr(settings, "LOGIN_SERVER_PORT", 2106)), timeout)
        fake = int(getattr(settings, "FAKE_PLAYERS_MIN", 0))
        return ServerStatus(game_online=game_online, login_online=login_online, players_online=fake)

    def get_top_pvp(self, limit: int = 10) -> list[RankingEntry]:
        return []

    def get_top_pk(self, limit: int = 10) -> list[RankingEntry]:
        return []

    def get_top_level(self, limit: int = 10) -> list[RankingEntry]:
        return []

    def get_top_online(self, limit: int = 10) -> list[RankingEntry]:
        return []

    def get_top_clans(self, limit: int = 10) -> list[RankingEntry]:
        return []

    def get_top_adena(self, limit: int = 10) -> list[RankingEntry]:
        return []

    def get_account(self, login: str) -> GameAccount | None:
        row = self._accounts.get(login.lower())
        if not row:
            return None
        return GameAccount(login=row["login"], email=row["email"], linked_user_id=row["linked_user_id"])

    def find_accounts_by_email(self, email: str) -> list[GameAccount]:
        target = email.strip().lower()
        return [
            GameAccount(login=row["login"], email=row["email"], linked_user_id=row["linked_user_id"])
            for row in self._accounts.values()
            if (row["email"] or "").lower() == target
        ]

    def get_account_by_login_and_email(self, login: str, email: str) -> GameAccount | None:
        account = self.get_account(login)
        if account is None or account.email.lower() != email.strip().lower():
            return None
        return account

    def register_account(self, login: str, password: str, email: str) -> GameAccount:
        key = login.lower()
        if key in self._accounts:
            raise GameAccountAlreadyExistsError()
        self._accounts[key] = {
            "login": login,
            "email": email,
            "password": self._hasher.hash(password),
            "linked_user_id": None,
            "access_level": 0,
        }
        self._characters.setdefault(key, [])
        return self.get_account(login)

    def validate_credentials(self, login: str, password: str) -> bool:
        row = self._accounts.get(login.lower())
        return bool(row and self._hasher.verify(password, row["password"]))

    def link_account(self, login: str, user_id: str) -> GameAccount:
        row = self._require_account(login)
        if row["linked_user_id"] and not same_linked_user(row["linked_user_id"], user_id):
            raise AccountAlreadyLinkedError()
        row["linked_user_id"] = user_id
        return self.get_account(login)

    def unlink_account(self, login: str, user_id: str) -> None:
        row = self._require_account(login)
        if not same_linked_user(row["linked_user_id"], user_id):
            raise GameAccountNotFoundError()
        row["linked_user_id"] = None

    def clear_account_link(self, login: str) -> GameAccount:
        row = self._require_account(login)
        row["linked_user_id"] = None
        return self.get_account(login)

    def update_account_password(self, login: str, password: str) -> None:
        row = self._require_account(login)
        row["password"] = self._hasher.hash(password)

    def list_characters(self, login: str) -> list[GameCharacter]:
        return list(self._characters.get(login.lower(), []))

    def get_character(self, login: str, char_id: int) -> GameCharacter | None:
        for char in self.list_characters(login):
            if char.char_id == char_id:
                return char
        return None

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
        start = start or CharacterStart()
        key = login.lower()
        if self.nickname_exists(name):
            from apps.server.domain.exceptions import NicknameTakenError

            raise NicknameTakenError()
        if len(self._characters.get(key, [])) >= 7:
            from apps.server.domain.exceptions import CharacterLimitReachedError

            raise CharacterLimitReachedError()
        all_chars = [c for char_list in self._characters.values() for c in char_list]
        max_id = max([c.char_id for c in all_chars] or [268435456])
        new_char = GameCharacter(
            char_id=max_id + 1,
            name=name,
            level=start.level,
            online=False,
            sex=sex,
            pvp=0,
            pk=0,
            class_id=class_id,
            title=start.title,
            clan_name="",
            is_clan_leader=False,
            karma=0,
            adena=sum(item.quantity for item in start.items if item.item_id == 57 and item.slot is None),
            online_time=0,
            last_access=int(time.time()),
            clan_id=0,
            ally_id=0,
            ally_name="",
            clan_crest_base64="",
            ally_crest_base64="",
            hair_style=hair_style,
            hair_color=hair_color,
            face=face,
        )
        self._items[new_char.char_id] = [GameItem(item.item_id, item_display_name(item.item_id), item.quantity, item.enchant, slot=item.slot, location="PAPERDOLL" if item.slot is not None else "INVENTORY") for item in start.items]
        self._characters.setdefault(key, []).append(new_char)
        return new_char

    def list_character_items(self, char_id: int) -> list[GameItem]:
        return [item for item in self._items.get(char_id, []) if item.slot is None]

    def list_character_equipment(self, char_id: int) -> list[GameItem]:
        return [item for item in self._items.get(char_id, []) if item.slot is not None]

    def list_character_skills(self, char_id: int) -> list[GameSkill]:
        return list(self._skills.get(char_id, []))

    def withdraw_item(
        self, char_id: int, item_id: int, quantity: int, enchant: int, login: str, modifiers=None,
    ) -> GameItem:
        from common.architecture.exceptions import ValidationDomainError

        char = self.get_character(login, char_id)
        if char is None or char.online:
            raise ValidationDomainError("Personagem não pertence à conta ou está online.")
        items = self._items.setdefault(char_id, [])
        matches = [
            index for index, item in enumerate(items)
            if item.slot is None and item.item_id == item_id and item.enchant == enchant
            and item.modifiers == (modifiers or NO_MODIFIERS)
        ]
        if sum(items[index].quantity for index in matches) < quantity:
            raise ValidationDomainError("Quantidade insuficiente no personagem.")
        name = items[matches[0]].name
        remaining = quantity
        for index in matches:
            item = items[index]
            take = min(remaining, item.quantity)
            items[index] = GameItem(
                item.item_id, item.name, item.quantity - take, item.enchant, location=item.location,
                modifiers=item.modifiers,
            )
            remaining -= take
            if remaining == 0:
                break
        self._items[char_id] = [item for item in items if item.slot is not None or item.quantity > 0]
        return GameItem(item_id, name, quantity, enchant, modifiers=modifiers or NO_MODIFIERS)

    def allows_online_delivery(self) -> bool:
        """Simula em memória a opção administrativa de entrega online, sem acesso ao jogo."""
        return bool(settings.LINEAGE_ALLOW_ONLINE_DELIVERY)

    def deposit_item(
        self, char_name: str, item_id: int, quantity: int, enchant: int, delivery_id: str = "",
        modifiers=None,
    ) -> None:
        char = self._find_char_by_name(char_name)
        if char.online and not self.allows_online_delivery():
            from apps.server.domain.exceptions import CharacterOfflineRequiredError

            raise CharacterOfflineRequiredError()
        modifiers = modifiers or NO_MODIFIERS
        items = self._items.setdefault(char.char_id, [])
        for index, item in enumerate(items):
            if item.item_id == item_id and item.enchant == enchant and item.slot is None and item.modifiers == modifiers:
                items[index] = GameItem(
                    item.item_id,
                    item.name,
                    item.quantity + quantity,
                    item.enchant,
                    location=item.location or "INVENTORY",
                    modifiers=modifiers,
                )
                return
        items.append(GameItem(item_id, f"Item {item_id}", quantity, enchant, location="INVENTORY", modifiers=modifiers))

    def nickname_exists(self, name: str) -> bool:
        lowered = name.lower()
        return any(char.name.lower() == lowered for chars in self._characters.values() for char in chars)

    def change_nickname(self, login: str, char_id: int, name: str) -> None:
        char = self._require_offline(login, char_id)
        if self.nickname_exists(name):
            raise NicknameTakenError()
        self._replace_character(login, char_id, replace(char, name=name, online=False))

    def change_sex(self, login: str, char_id: int, sex: int) -> None:
        char = self._require_offline(login, char_id)
        self._replace_character(login, char_id, replace(char, sex=sex, online=False))

    def unstuck(self, login: str, char_id: int, location: dict[str, int] | None = None) -> None:
        self._require_offline(login, char_id)

    def supports(self, capability: str) -> bool:
        return capability == "MODERATION" or capability in SERVICE_CAPABILITIES

    def search_moderation_characters(
        self,
        *,
        like: str,
        online_filter: int,
        banned_filter: int,
        limit: int,
        offset: int,
    ) -> list[ModerationCharacter]:
        rows = self._moderation_matches(like, online_filter, banned_filter)
        return rows[offset : offset + limit]

    def count_moderation_characters(
        self,
        *,
        like: str,
        online_filter: int,
        banned_filter: int,
    ) -> int:
        return len(self._moderation_matches(like, online_filter, banned_filter))

    def get_moderation_character(self, char_id: int) -> ModerationCharacter | None:
        for login, chars in self._characters.items():
            for char in chars:
                if char.char_id == char_id:
                    return self._to_moderation(login, char)
        return None

    def set_account_access_level(self, login: str, level: int) -> None:
        row = self._require_account(login)
        row["access_level"] = int(level)

    def kick_character(self, login: str, char_id: int) -> None:
        char = self.get_character(login, char_id)
        if char is None:
            raise GameAccountNotFoundError("Personagem não encontrado nesta conta.")
        self._replace_character(login, char_id, replace(char, online=False))

    def move_character(self, login: str, char_id: int, x: int, y: int, z: int) -> None:
        if self.get_character(login, char_id) is None:
            raise GameAccountNotFoundError("Personagem não encontrado nesta conta.")
        self._char_coords[char_id] = (int(x), int(y), int(z))

    def teleport(self, login: str, char_id: int, x: int, y: int, z: int) -> None:
        self._require_offline(login, char_id)

    def change_appearance(
        self, login: str, char_id: int, hair_style: int, hair_color: int, face: int
    ) -> None:
        char = self._require_offline(login, char_id)
        self._replace_character(
            login,
            char_id,
            replace(char, hair_style=hair_style, hair_color=hair_color, face=face, online=False),
        )

    def clear_karma(self, login: str, char_id: int) -> None:
        char = self._require_offline(login, char_id)
        self._replace_character(login, char_id, replace(char, karma=0, online=False))

    def clear_pk(self, login: str, char_id: int) -> None:
        char = self._require_offline(login, char_id)
        self._replace_character(login, char_id, replace(char, pk=0, online=False))

    def list_private_stores(self) -> list[GameStore]:
        return list(self._stores)

    def list_private_store_items(self) -> list[GameStoreItem]:
        return list(self._store_items)

    def count_characters(self, login: str) -> int:
        return len(self.list_characters(login))

    def verify_character_ownership(self, char_id: int, account: str) -> bool:
        return self.get_character(account, char_id) is not None

    def transfer_character(self, char_id: int, new_account: str, *, from_account: str) -> None:
        origin_login = None
        moved: GameCharacter | None = None
        expected = from_account.lower()
        for login, chars in self._characters.items():
            for char in chars:
                if char.char_id == char_id:
                    origin_login = login
                    moved = char
                    break
            if moved is not None:
                break
        if origin_login is None or moved is None or origin_login != expected:
            raise GameAccountNotFoundError("Não foi possível transferir o personagem.")
        self._characters[origin_login] = [char for char in self._characters[origin_login] if char.char_id != char_id]
        key = new_account.lower()
        self._accounts.setdefault(
            key,
            {"login": new_account, "email": "", "password": "", "linked_user_id": None, "access_level": 0},
        )
        self._characters.setdefault(key, []).append(moved)

    def query(self, name: str, params: dict | None = None) -> list[dict]:
        return []

    def seed_character(
        self,
        login: str,
        name: str,
        *,
        items: list[GameItem] | None = None,
        skills: list[GameSkill] | None = None,
        **stats,
    ) -> GameCharacter:
        """Apenas testes/dev: cria um personagem no gateway em memória."""
        key = login.lower()
        self._accounts.setdefault(
            key,
            {"login": login, "email": "", "password": "", "linked_user_id": None, "access_level": 0},
        )
        char = GameCharacter(
            self._next_char_id,
            name,
            int(stats.pop("level", 1)),
            bool(stats.pop("online", False)),
            int(stats.pop("sex", 0)),
            **stats,
        )
        self._next_char_id += 1
        self._characters.setdefault(key, []).append(char)
        self._items[char.char_id] = [self._normalize_item(item) for item in items or []]
        self._skills[char.char_id] = list(skills or [])
        self._char_coords[char.char_id] = (83400, 147943, -3404)
        return char

    def seed_store(
        self,
        *,
        char_id: int,
        name: str,
        store_type: int = 1,
        title: str = "",
        items: list[GameStoreItem] | None = None,
        x: int = 83400,
        y: int = 147943,
        z: int = -3404,
        clan_name: str = "",
        sex: int = 0,
        class_id: int = 0,
    ) -> GameStore:
        """Apenas testes/dev: publica uma loja offline em memória."""
        store = GameStore(
            char_id=char_id,
            name=name,
            store_type=store_type,
            title=title,
            x=x,
            y=y,
            z=z,
            clan_name=clan_name,
            sex=sex,
            class_id=class_id,
        )
        self._stores.append(store)
        for item in items or []:
            self._store_items.append(
                GameStoreItem(
                    item_id=item.item_id,
                    quantity=item.quantity,
                    price=item.price,
                    enchant=item.enchant,
                    char_id=char_id,
                )
            )
        return store

    @staticmethod
    def _normalize_item(item: GameItem) -> GameItem:
        if item.location:
            return item
        location = "PAPERDOLL" if item.slot is not None else "INVENTORY"
        return GameItem(item.item_id, item.name, item.quantity, item.enchant, item.slot, location, item.modifiers)

    def _require_account(self, login: str) -> dict:
        row = self._accounts.get(login.lower())
        if not row:
            raise GameAccountNotFoundError()
        return row

    def _require_offline(self, login: str, char_id: int) -> GameCharacter:
        return require_offline_character(self.get_character(login, char_id))

    def _replace_character(self, login: str, char_id: int, updated: GameCharacter) -> None:
        chars = self._characters[login.lower()]
        self._characters[login.lower()] = [updated if item.char_id == char_id else item for item in chars]

    def _moderation_matches(self, like: str, online_filter: int, banned_filter: int) -> list[ModerationCharacter]:
        needle = like.strip("%").lower()
        rows: list[ModerationCharacter] = []
        for login, chars in self._characters.items():
            account = self._accounts.get(login.lower(), {})
            access = int(account.get("access_level") or 0)
            email = str(account.get("email") or "")
            for char in chars:
                haystack = (char.name, login, email)
                if needle and not any(needle in value.lower() for value in haystack):
                    continue
                if online_filter >= 0 and int(bool(char.online)) != online_filter:
                    continue
                if banned_filter == 1 and access >= 0:
                    continue
                if banned_filter == 0 and access < 0:
                    continue
                rows.append(self._to_moderation(login, char))
        rows.sort(key=lambda item: (not item.online, -item.level, item.name.lower()))
        return rows

    def _to_moderation(self, login: str, char: GameCharacter) -> ModerationCharacter:
        account = self._accounts.get(login.lower(), {})
        linked = account.get("linked_user_id")
        x, y, z = self._char_coords.get(char.char_id, (83400, 147943, -3404))
        return ModerationCharacter(
            char_id=char.char_id,
            name=char.name,
            login=account.get("login") or login,
            email=str(account.get("email") or ""),
            level=char.level,
            online=char.online,
            sex=char.sex,
            class_id=char.class_id,
            title=char.title,
            clan_name=char.clan_name,
            pvp=char.pvp,
            pk=char.pk,
            karma=char.karma,
            online_time=char.online_time,
            last_access=char.last_access,
            account_access=int(account.get("access_level") or 0),
            char_access=0,
            x=x,
            y=y,
            z=z,
            linked_user_id=str(linked) if linked else None,
        )

    def _find_char_by_name(self, name: str) -> GameCharacter:
        for chars in self._characters.values():
            for char in chars:
                if char.name.lower() == name.lower():
                    return char
        raise GameAccountNotFoundError("Personagem não encontrado.")
