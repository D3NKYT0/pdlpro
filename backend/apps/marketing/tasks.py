"""Tarefas Celery da Conversions API (reenvio da fila e limpeza)."""

from __future__ import annotations

from celery import shared_task

from apps.marketing.application.use_cases import (
    FlushConversionsUseCase,
    PurgeSentConversionsUseCase,
)
from common.di.bootstrap import DependencyInjection


@shared_task(name="apps.marketing.tasks.flush_meta_events")
def flush_meta_events():
    """Envia o próximo lote pendente e apaga entregas com mais de 7 dias."""

    scope = DependencyInjection.root().create_scope()
    result = scope.resolve(FlushConversionsUseCase).execute()
    purged = scope.resolve(PurgeSentConversionsUseCase).execute(7)
    return {"sent": result.sent, "failed": result.failed, "skipped": result.skipped, "purged": purged}
