"""Envia a fila da Conversions API pela linha de comando (cron ou diagnóstico)."""

from __future__ import annotations

from django.core.management.base import BaseCommand

from apps.marketing.application.use_cases import (
    FlushConversionsUseCase,
    PurgeSentConversionsUseCase,
)
from common.di.bootstrap import DependencyInjection


class Command(BaseCommand):
    help = "Envia os eventos pendentes da Conversions API da Meta e limpa entregas antigas."

    def add_arguments(self, parser):
        parser.add_argument("--batches", type=int, default=10, help="Número máximo de lotes de 500 eventos.")
        parser.add_argument("--purge-days", type=int, default=7, help="Apaga eventos enviados há mais dias.")

    def handle(self, *args, **options):
        scope = DependencyInjection.root().create_scope()
        flush = scope.resolve(FlushConversionsUseCase)
        sent = failed = 0
        for _ in range(max(options["batches"], 1)):
            result = flush.execute()
            if result.skipped:
                self.stdout.write(f"skipped: {result.skipped}")
                break
            sent += result.sent
            failed += result.failed
            if not result.sent:
                break
        purged = scope.resolve(PurgeSentConversionsUseCase).execute(options["purge_days"])
        self.stdout.write(f"sent={sent} failed={failed} purged={purged}")
