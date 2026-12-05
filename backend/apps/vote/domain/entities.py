"""Objetos de dados do vote reward, sem ORM."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from uuid import UUID


@dataclass(frozen=True, slots=True)
class TopsiteConfig:
    """Topsite configurado pela equipe.

    ``api_key`` chega aberta só para a aplicação montar a URL de conferência; a apresentação
    expõe apenas ``has_api_key``. ``vote_url``/``check_url`` vazios usam o modelo do provedor.
    ``rewards`` segue o formato de ``apps.games.application.rewards`` com ``chance`` opcional.
    """

    id: UUID
    name: str
    provider: str
    enabled: bool
    position: int
    cooldown_hours: int
    banner_url: str = ""
    vote_url: str = ""
    check_url: str = ""
    success_pattern: str = ""
    api_key: str = ""
    server_id: str = ""
    username: str = ""
    rewards: list[dict] = field(default_factory=list)


@dataclass(frozen=True, slots=True)
class VoteSettingsData:
    """Configuração global do vote reward (linha única)."""

    enabled: bool = True
    delivery_mode: str = "bag"
    ip_lock: bool = True
    check_timeout: int = 8
    combo_enabled: bool = False
    combo_window_hours: int = 12
    combo_rewards: list[dict] = field(default_factory=list)
    ranking_enabled: bool = True
    ranking_size: int = 10


@dataclass(frozen=True, slots=True)
class VoteClaimRecord:
    """Resgate registrado: voto confirmado de um topsite ou bônus de combo."""

    id: UUID
    kind: str
    topsite_id: UUID | None
    topsite_name: str
    rewards: list[dict]
    delivered_to: str
    created_at: datetime
    ip: str | None = None
    username: str = ""


@dataclass(frozen=True, slots=True)
class HttpResult:
    """Resposta crua de um topsite: status HTTP e corpo truncado."""

    status: int
    body: str
