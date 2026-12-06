"""Portas do vote reward: persistência e conferência HTTP nos topsites."""

from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import datetime
from typing import Any
from uuid import UUID

from apps.vote.domain.entities import (
    HttpResult,
    TopsiteConfig,
    VoteClaimRecord,
    VoteSettingsData,
)


class IVoteRepository(ABC):
    """Persistência de configuração, topsites e resgates de voto.

    O adaptador sela ``api_key`` em repouso. ``lock_user`` precisa ser chamado dentro da unidade
    de trabalho: serializa os resgates do mesmo jogador.
    """

    @abstractmethod
    def get_settings(self) -> VoteSettingsData: ...

    @abstractmethod
    def save_settings(self, values: dict) -> VoteSettingsData: ...

    @abstractmethod
    def list_topsites(self, *, enabled_only: bool = False) -> list[TopsiteConfig]: ...

    @abstractmethod
    def get_topsite(self, topsite_id: UUID, *, enabled_only: bool = False) -> TopsiteConfig | None: ...

    @abstractmethod
    def create_topsite(self, values: dict) -> TopsiteConfig: ...

    @abstractmethod
    def update_topsite(self, topsite_id: UUID, values: dict) -> TopsiteConfig | None:
        """Atualiza os campos informados; ``api_key`` ausente preserva a chave atual."""

    @abstractmethod
    def delete_topsite(self, topsite_id: UUID) -> bool: ...

    @abstractmethod
    def lock_user(self, user_id: UUID) -> Any: ...

    @abstractmethod
    def last_claims_by_site(self, user_id: UUID) -> dict[str, datetime]:
        """Último resgate de voto do jogador por topsite (chave: UUID em texto)."""

    @abstractmethod
    def last_ip_claim_at(self, topsite_id: UUID, ip: str, *, exclude_user_id: UUID) -> datetime | None:
        """Último resgate do topsite feito por outro usuário a partir do mesmo IP."""

    @abstractmethod
    def claimed_sites_since(self, user_id: UUID, since: datetime) -> set[str]: ...

    @abstractmethod
    def last_combo_at(self, user_id: UUID) -> datetime | None: ...

    @abstractmethod
    def create_claim(
        self,
        user: Any,
        *,
        kind: str,
        topsite_id: UUID | None,
        ip: str | None,
        rewards: list[dict],
        delivered_to: str,
    ) -> VoteClaimRecord: ...

    @abstractmethod
    def list_claims(self, user_id: UUID, *, limit: int = 20) -> list[VoteClaimRecord]: ...

    @abstractmethod
    def count_votes(self, user_id: UUID, *, since: datetime | None = None) -> int: ...

    @abstractmethod
    def ranking(self, since: datetime, *, limit: int = 10) -> list[dict]:
        """Jogadores com mais votos desde ``since``: ``name`` público e ``votes``."""

    @abstractmethod
    def staff_overview(self, *, day_start: datetime, month_start: datetime) -> dict[str, dict]:
        """Contagem de votos por topsite (hoje, mês, total), chave UUID em texto."""

    @abstractmethod
    def list_recent_claims(self, *, limit: int = 50, query: str = "") -> list[VoteClaimRecord]: ...


class IVoteCheckGateway(ABC):
    """Consulta HTTP GET às APIs dos topsites.

    Implementações limitam o tamanho do corpo e respeitam ``timeout``; erros de rede viram
    ``ConnectionError`` para a aplicação traduzir em indisponibilidade. ``headers`` traz
    cabeçalhos extras exigidos pelo topsite (ex.: ``Authorization`` do 4TOP).
    """

    @abstractmethod
    def fetch(self, url: str, *, timeout: int, headers: dict[str, str] | None = None) -> HttpResult: ...
