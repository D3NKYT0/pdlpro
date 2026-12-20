from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from apps.server.domain.exceptions import ExchangeReceiptsPermissionError
from apps.server.domain.gateways import ILineageGateway
from apps.staff.infrastructure.integrations import bootstrap_integration_overlay
from common.di.bootstrap import DependencyInjection


def receipts_permission_message(exc: ExchangeReceiptsPermissionError) -> str:
    """Texto para o operador: o SQL que o root roda para criar a tabela e liberar o usuário do painel."""
    return (
        "O usuário do banco do jogo não tem permissão para criar a tabela pdl_exchange_receipts.\n"
        "Rode como root (ou outro administrador) no banco do jogo:\n\n"
        f"{exc.details['create_sql']}\n{exc.details['grant_sql']}\n\n"
        "Depois execute este comando de novo: ele reconhece a tabela existente e não tenta criá-la."
    )


class Command(BaseCommand):
    """Comando Django ``prepare_game_exchange``.

    Cria a tabela de recibos idempotentes no banco do jogo quando ela ainda não existe; não
    modifica personagens ou itens. Uma tabela criada antes pelo root é reaproveitada sem pedir
    o privilégio CREATE. Sem esse privilégio, o erro mostra o CREATE e o GRANT a executar.
    Execute ``python manage.py prepare_game_exchange --help`` para consultar opções antes de
    rodar a rotina no ambiente desejado.
    """

    help = "Cria a tabela de recibos idempotentes no banco do jogo; não modifica personagens ou itens."

    def handle(self, *args, **options):
        bootstrap_integration_overlay()
        if not settings.LINEAGE_DB_ENABLED:
            raise CommandError(
                "Ative LINEAGE_DB_ENABLED e configure o banco do jogo antes de preparar recibos."
            )
        gateway = DependencyInjection.root().resolve(ILineageGateway)
        gateway.ensure_columns()
        try:
            created = gateway.prepare_exchange_receipts()
        except ExchangeReceiptsPermissionError as exc:
            raise CommandError(receipts_permission_message(exc)) from exc
        try:
            gateway.assert_exchange_ready()
        except Exception as exc:
            raise CommandError(
                "Recibos prontos, mas characters, items, a fila de entrega do jogo e os recibos "
                "precisam usar InnoDB e estar acessíveis ao usuário do painel. Verifique as tabelas "
                f"com o administrador do servidor. {exc}"
            ) from exc
        if created:
            self.stdout.write(self.style.SUCCESS("Tabela pdl_exchange_receipts criada e verificada."))
        else:
            self.stdout.write(self.style.SUCCESS("Tabela pdl_exchange_receipts já existia; câmbio verificado."))
