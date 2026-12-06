from common.architecture.exceptions import (
    ConflictError,
    DomainError,
    EntityNotFoundError,
    ValidationDomainError,
)


class LineageUnavailableError(DomainError):
    """Falha de domínio: O banco do servidor Lineage não está disponível.

    A apresentação expõe o código ``LINEAGE_UNAVAILABLE`` com status HTTP 503. Lance esta
    exceção quando a condição ocorrer na regra de negócio.
    """

    error_code = "LINEAGE_UNAVAILABLE"
    status_code = 503
    message = "O banco do servidor Lineage não está disponível."


class ExchangeReceiptsPermissionError(DomainError):
    """Falha de domínio: o usuário do banco do jogo não pode criar ``pdl_exchange_receipts``.

    Lançada por ``prepare_exchange_receipts`` quando o MySQL/MariaDB nega o CREATE (erro 1142).
    ``details`` traz ``create_sql`` e ``grant_sql``: o administrador cria a tabela e concede
    SELECT, INSERT, UPDATE e DELETE como root; depois o comando reconhece a tabela existente.
    """

    error_code = "EXCHANGE_RECEIPTS_PERMISSION"
    status_code = 503
    message = "O usuário do banco do jogo não tem permissão para criar a tabela de recibos."


class AccountColumnsPermissionError(DomainError):
    """Falha de domínio: o usuário do banco do jogo não pode alterar ``accounts``.

    Lançada por ``ensure_columns(strict=True)`` quando o ALTER das colunas do PDL é negado
    (erro 1142). ``details["alter_sql"]`` lista os ALTER que o administrador roda como root.
    """

    error_code = "ACCOUNT_COLUMNS_PERMISSION"
    status_code = 503
    message = "O usuário do banco do jogo não tem permissão para alterar a tabela accounts."


class LineageSslFileMissingError(LineageUnavailableError):
    """Falha de configuração: um arquivo TLS do MySQL Lineage não existe no painel.

    Acontece quando ``LINEAGE_DB_SSL_CA`` (ou ``_CERT``/``_KEY``) aponta para um caminho
    que o processo não enxerga, por exemplo o volume ``secrets/lineage-mysql`` sem o
    ``ca.pem``. A apresentação expõe ``LINEAGE_SSL_FILE_MISSING`` com HTTP 503; o caminho
    fica em ``missing_paths`` só para o log, nunca no corpo da resposta.
    """

    error_code = "LINEAGE_SSL_FILE_MISSING"
    status_code = 503
    message = "O certificado TLS do banco Lineage não foi encontrado no servidor do painel."

    def __init__(self, missing_paths: list[str] | tuple[str, ...] = ()) -> None:
        super().__init__()
        self.missing_paths = tuple(missing_paths)


class GameAccountNotFoundError(EntityNotFoundError):
    """Falha de domínio: Conta Lineage não encontrada.

    A apresentação expõe o código ``GAME_ACCOUNT_NOT_FOUND``. Lance esta exceção quando a
    condição ocorrer na regra de negócio.
    """

    error_code = "GAME_ACCOUNT_NOT_FOUND"
    message = "Conta Lineage não encontrada."


class GameAccountAlreadyExistsError(ConflictError):
    """Falha de domínio: Já existe uma conta Lineage com este login.

    A apresentação expõe o código ``GAME_ACCOUNT_EXISTS``. Lance esta exceção quando a condição
    ocorrer na regra de negócio.
    """

    error_code = "GAME_ACCOUNT_EXISTS"
    message = "Já existe uma conta Lineage com este login."


class ComingSoonL2RegistrationRestrictedError(DomainError):
    """Falha de domínio: criação de conta L2 fechada durante o Coming Soon.

    A apresentação expõe o código ``COMING_SOON_L2_REGISTRATION_RESTRICTED`` com status HTTP 403.
    """

    error_code = "COMING_SOON_L2_REGISTRATION_RESTRICTED"
    status_code = 403
    message = (
        "O servidor está em período de lançamento. A criação de contas do jogo está fechada no momento."
    )


class AccountAlreadyLinkedError(ConflictError):
    """Falha de domínio: Esta conta Lineage já está vinculada.

    A apresentação expõe o código ``ACCOUNT_ALREADY_LINKED``. Lance esta exceção quando a
    condição ocorrer na regra de negócio.
    """

    error_code = "ACCOUNT_ALREADY_LINKED"
    message = "Esta conta Lineage já está vinculada."


class LinkSlotLimitError(DomainError):
    """Falha de domínio: Limite de contas vinculadas atingido. Compre um slot extra.

    A apresentação expõe o código ``LINK_SLOT_LIMIT`` com status HTTP 400. Lance esta exceção
    quando a condição ocorrer na regra de negócio.
    """

    error_code = "LINK_SLOT_LIMIT"
    status_code = 400
    message = "Limite de contas vinculadas atingido. Compre um slot extra."


class CharacterOfflineRequiredError(ValidationDomainError):
    """Falha de domínio: O personagem precisa estar offline.

    A apresentação expõe o código ``CHARACTER_MUST_BE_OFFLINE``. Lance esta exceção quando a
    condição ocorrer na regra de negócio.
    """

    error_code = "CHARACTER_MUST_BE_OFFLINE"
    message = "O personagem precisa estar offline."


class NicknameTakenError(ConflictError):
    """Falha de domínio: Este nick já está em uso.

    A apresentação expõe o código ``NICKNAME_TAKEN``. Lance esta exceção quando a condição
    ocorrer na regra de negócio.
    """

    error_code = "NICKNAME_TAKEN"
    message = "Este nick já está em uso."


class CharacterServiceUnavailableError(ValidationDomainError):
    """Falha de domínio: O serviço de personagem não está disponível neste servidor.

    A apresentação expõe o código ``SERVICE_UNAVAILABLE``. Lance quando o dialeto não tiver
    a consulta ou a staff tiver desativado o serviço.
    """

    error_code = "SERVICE_UNAVAILABLE"
    message = "Este serviço não está disponível neste servidor."


class CharacterLimitReachedError(ValidationDomainError):
    """Falha de domínio: Limite de personagens atingido nesta conta (máximo de 7).

    A apresentação expõe o código ``CHARACTER_LIMIT_REACHED``. Lance quando a conta
    já atingir o limite de 7 personagens.
    """

    error_code = "CHARACTER_LIMIT_REACHED"
    message = "Limite de personagens atingido. Uma conta pode ter até 7 personagens."

