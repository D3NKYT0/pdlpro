from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from apps.server.domain.exceptions import (
    AccountColumnsPermissionError,
    ExchangeReceiptsPermissionError,
)
from apps.server.domain.gateways import ILineageGateway
from apps.server.management.commands.prepare_game_exchange import (
    receipts_permission_message,
)
from apps.staff.infrastructure.integrations import bootstrap_integration_overlay
from common.di.bootstrap import DependencyInjection


def account_columns_permission_message(exc: AccountColumnsPermissionError) -> str:
    """Texto para o operador: os ALTER que o root roda para criar as colunas do PDL em accounts."""
    return (
        "O usuário do banco do jogo não tem permissão para alterar a tabela accounts.\n"
        "Rode como root (ou outro administrador) no banco do jogo:\n\n"
        + "\n".join(exc.details["alter_sql"])
        + "\n\nDepois execute este comando de novo: ele só altera as colunas que ainda faltam."
    )


class Command(BaseCommand):
    """Comando Django ``prepare_lineage_database``.

    Verifica e adiciona na tabela accounts do jogo as colunas exigidas pelo PDL PRO:
    email, created_time e linked_uuid.
    Opcionalmente também prepara a tabela pdl_exchange_receipts com a flag --with-exchange.
    """

    help = "Verifica e prepara as colunas do PDL na tabela accounts do Lineage 2 (email, created_time, linked_uuid)."

    def add_arguments(self, parser):
        parser.add_argument(
            "--with-exchange",
            action="store_true",
            default=False,
            help="Também prepara a tabela pdl_exchange_receipts para o câmbio de moedas.",
        )

    def handle(self, *args, **options):
        bootstrap_integration_overlay()
        if not getattr(settings, "LINEAGE_DB_ENABLED", False):
            raise CommandError(
                "Ative LINEAGE_DB_ENABLED e configure o banco do jogo antes de preparar as colunas."
            )
        gateway = DependencyInjection.root().resolve(ILineageGateway)
        try:
            added = gateway.ensure_columns(strict=True)
        except AccountColumnsPermissionError as exc:
            raise CommandError(account_columns_permission_message(exc)) from exc
        except Exception as exc:
            raise CommandError(f"Não foi possível verificar a tabela accounts do jogo: {exc}") from exc
        if added:
            self.stdout.write(
                self.style.SUCCESS(f"Colunas adicionadas à tabela accounts com sucesso: {', '.join(added)}")
            )
        else:
            self.stdout.write(
                self.style.SUCCESS("Tabela accounts verificada: todas as colunas necessárias (email, created_time, linked_uuid) já existem.")
            )

        if options.get("with_exchange"):
            prepare = getattr(gateway, "prepare_exchange_receipts", None)
            assert_ready = getattr(gateway, "assert_exchange_ready", None)
            if callable(prepare) and callable(assert_ready):
                try:
                    prepare()
                except ExchangeReceiptsPermissionError as exc:
                    raise CommandError(receipts_permission_message(exc)) from exc
                except Exception as exc:
                    raise CommandError(
                        "Falha ao preparar tabela pdl_exchange_receipts. Verifique se o MySQL suporta InnoDB."
                    ) from exc
                try:
                    assert_ready()
                    self.stdout.write(self.style.SUCCESS("Tabela pdl_exchange_receipts preparada."))
                except Exception as exc:
                    raise CommandError(
                        "Falha ao preparar tabela pdl_exchange_receipts. Verifique se o MySQL suporta InnoDB. "
                        f"{exc}"
                    ) from exc
