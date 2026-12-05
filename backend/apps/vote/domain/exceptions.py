from common.architecture.exceptions import (
    ConflictError,
    DomainError,
    EntityNotFoundError,
    ValidationDomainError,
)


class TopsiteNotFoundError(EntityNotFoundError):
    """Falha de domínio: topsite inexistente ou desativado.

    A apresentação expõe o código ``TOPSITE_NOT_FOUND`` com status HTTP 404.
    """

    error_code = "TOPSITE_NOT_FOUND"
    message = "Topsite não encontrado."


class VoteDisabledError(DomainError):
    """Falha de domínio: o sistema de votos está desligado pela equipe.

    A apresentação expõe o código ``VOTE_DISABLED`` com status HTTP 403.
    """

    error_code = "VOTE_DISABLED"
    status_code = 403
    message = "O sistema de votos está desativado no momento."


class VoteCooldownError(ConflictError):
    """Falha de domínio: o jogador já resgatou este topsite dentro do intervalo.

    A apresentação expõe o código ``VOTE_COOLDOWN`` com status HTTP 409; ``details`` traz
    ``next_vote_at`` em ISO 8601.
    """

    error_code = "VOTE_COOLDOWN"
    message = "Você já resgatou o voto deste topsite. Aguarde o próximo intervalo."


class VoteIpInUseError(ConflictError):
    """Falha de domínio: outra conta do painel já resgatou este topsite pelo mesmo IP.

    A apresentação expõe o código ``VOTE_IP_IN_USE`` com status HTTP 409.
    """

    error_code = "VOTE_IP_IN_USE"
    message = "Este IP já resgatou o voto deste topsite em outra conta. Aguarde o próximo intervalo."


class VoteNotConfirmedError(ValidationDomainError):
    """Falha de domínio: o topsite ainda não confirmou o voto do jogador.

    A apresentação expõe o código ``VOTE_NOT_CONFIRMED`` com status HTTP 400.
    """

    error_code = "VOTE_NOT_CONFIRMED"
    message = "O topsite ainda não confirmou o seu voto. Vote, aguarde alguns segundos e tente novamente."


class VoteCheckUnavailableError(DomainError):
    """Falha de domínio: o topsite não respondeu ou devolveu algo ilegível.

    A apresentação expõe o código ``VOTE_CHECK_UNAVAILABLE`` com status HTTP 502.
    """

    error_code = "VOTE_CHECK_UNAVAILABLE"
    status_code = 502
    message = "Não foi possível consultar o topsite agora. Tente novamente em instantes."


class InvalidVoteConfigError(ValidationDomainError):
    """Falha de domínio: configuração de topsite ou de vote inválida.

    A apresentação expõe o código ``INVALID_VOTE_CONFIG`` com status HTTP 400.
    """

    error_code = "INVALID_VOTE_CONFIG"
    message = "Configuração de vote inválida."
