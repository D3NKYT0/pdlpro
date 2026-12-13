"""Agendamento do envio da fila da Conversions API.

``META_CAPI_DELIVERY`` escolhe o modo:

- ``thread`` (padrão): após o commit, uma thread do processo envia o lote. Não bloqueia a
  resposta e não exige Celery/Redis.
- ``inline``: envia logo após o commit, na mesma thread (testes e depuração).
- ``queue``: só grava; o envio fica para ``python manage.py flush_meta_events`` ou para a tarefa
  Celery ``apps.marketing.tasks.flush_meta_events`` (beat a cada minuto).

Falhas ficam na fila e são reenviadas no próximo envio, em qualquer modo.
"""

from __future__ import annotations

import logging
import threading
from concurrent.futures import ThreadPoolExecutor

from django.conf import settings
from django.db import close_old_connections, transaction

from apps.marketing.domain.repositories import IConversionDispatcher

logger = logging.getLogger(__name__)

_executor: ThreadPoolExecutor | None = None
_executor_lock = threading.Lock()
_pending_flag = threading.Event()


def run_flush() -> None:
    """Resolve o caso de uso num escopo próprio e envia um lote."""

    from apps.marketing.application.use_cases import FlushConversionsUseCase
    from common.di.bootstrap import DependencyInjection

    try:
        scope = DependencyInjection.root().create_scope()
        scope.resolve(FlushConversionsUseCase).execute()
    except Exception:
        logger.exception("Falha ao enviar a fila da Conversions API")


def _thread_flush() -> None:
    _pending_flag.clear()
    close_old_connections()
    try:
        run_flush()
    finally:
        close_old_connections()


def _get_executor() -> ThreadPoolExecutor:
    global _executor
    with _executor_lock:
        if _executor is None:
            _executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="meta-capi")
        return _executor


class ConfiguredConversionDispatcher(IConversionDispatcher):
    """Agenda o envio conforme ``META_CAPI_DELIVERY`` sempre depois do commit da transação."""

    def schedule_flush(self) -> None:
        mode = str(getattr(settings, "META_CAPI_DELIVERY", "thread") or "thread").strip().lower()
        if mode == "queue":
            return
        if mode == "inline":
            transaction.on_commit(run_flush)
            return

        def submit() -> None:
            # Junta rajadas de eventos (navegação rápida) em um único envio pendente.
            if _pending_flag.is_set():
                return
            _pending_flag.set()
            _get_executor().submit(_thread_flush)

        transaction.on_commit(submit)
