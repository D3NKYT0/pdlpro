from django.core.exceptions import ValidationError
from django.utils.translation import gettext as _


def validate_ascii_username(value: str) -> None:
    """Valida um nome alfanumérico com comprimento de 3 a 16 caracteres.

    Lança ValidationError do Django para valores inválidos. Apesar do nome histórico, usa
    str.isalnum(), que também aceita letras e números Unicode; não garante que a entrada
    contenha apenas ASCII.
    """

    if not value or not value.isalnum():
        raise ValidationError(_("Use apenas letras e números, sem espaços ou símbolos."))
    if len(value) < 3 or len(value) > 16:
        raise ValidationError(_("O nome de usuário deve ter entre 3 e 16 caracteres."))


def validate_safe_link(value: str) -> None:
    """Validador de modelo/formulário para links de navegação editáveis pela equipe.

    Aceita vazio, caminhos internos e ``https://``; ver ``common.safe_links.is_safe_link``.
    """

    from common.safe_links import is_safe_link

    if not is_safe_link(value):
        raise ValidationError(_("Use um caminho interno (/pagina) ou um endereço https://."))
