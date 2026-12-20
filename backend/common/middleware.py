from __future__ import annotations

import json
import logging
import re
from collections.abc import Mapping
from time import perf_counter
from uuid import uuid4

from django.core.serializers.json import DjangoJSONEncoder

from common.di.bootstrap import DependencyInjection
from common.error_contract import build_error_payload
from common.observability import bind_request_id, reset_request_id

logger = logging.getLogger(__name__)

_SAFE_REQUEST_ID = re.compile(r"^[A-Za-z0-9._:-]{1,128}$")


class RequestIdMiddleware:
    """Propaga um identificador de correlação em toda requisição e resposta.

    Aceita X-Request-ID com 1 a 128 caracteres alfanuméricos ou ``._:-``; quando ausente ou
    inválido, gera um UUID hexadecimal. Disponibiliza ``request.request_id`` para logs e para o
    contrato de erro da API.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        incoming = request.headers.get("X-Request-ID", "").strip()
        request.request_id = (
            incoming if _SAFE_REQUEST_ID.fullmatch(incoming) else uuid4().hex
        )
        token = bind_request_id(request.request_id)
        try:
            response = self.get_response(request)
            response["X-Request-ID"] = request.request_id
            return response
        finally:
            reset_request_id(token)


_HTML_CSP_PREFIXES = ("/admin/", "/api/docs/", "/api/schema", "/i18n/")


def uses_html_content_security_policy(path: str) -> bool:
    """Jazzmin, Spectacular e ``setlang`` ainda dependem de script inline."""

    return path == "/admin" or path.startswith(_HTML_CSP_PREFIXES)


class SecurityHeadersMiddleware:
    """Aplica a política CSP também quando o Django é acessado sem o proxy Nginx.

    Respostas JSON e a SPA usam ``CONTENT_SECURITY_POLICY`` (sem
    ``script-src 'unsafe-inline'``). HTML de admin, schema e troca de idioma
    usam ``CONTENT_SECURITY_POLICY_HTML``.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        from django.conf import settings

        response = self.get_response(request)
        response.setdefault(
            "Content-Security-Policy",
            self.policy_for(request.path, settings),
        )
        return response

    @staticmethod
    def policy_for(path: str, settings) -> str:
        if uses_html_content_security_policy(path):
            return getattr(settings, "CONTENT_SECURITY_POLICY_HTML", settings.CONTENT_SECURITY_POLICY)
        return settings.CONTENT_SECURITY_POLICY


def _api_accept_language_applies(path: str) -> bool:
    """``Accept-Language`` só prevalece sobre o cookie em contratos JSON da API.

    Swagger/ReDoc vivem sob ``/api/docs/`` mas usam o seletor ``setlang`` (cookie),
    como o admin. Sem esta exclusão, o idioma do navegador (ex.: ``pt-BR``) anula
    a escolha do usuário e o schema volta com ``?lang=pt``.
    """
    if not path.startswith("/api/"):
        return False
    return not path.startswith("/api/docs/")


class ApiLanguageMiddleware:
    """Ativa o gettext Django a partir de ``?lang=``, ``X-Language`` ou ``Accept-Language``.

    Prioridade na API: query ``lang`` → ``X-Language`` → ``Accept-Language`` →
    idioma já escolhido pelo ``LocaleMiddleware`` (cookie / sessão). Fora de
    ``/api/`` e em ``/api/docs/``, ``Accept-Language`` não sobrescreve o cookie
    do admin/docs (setlang). O domínio permanece sem Django; a borda HTTP e
    templates admin usam o locale ativo.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        from common.i18n import (
            activate_language,
            from_django_language,
            parse_accept_language,
            resolve_language,
        )

        accept = None
        if _api_accept_language_applies(request.path):
            accept = parse_accept_language(request.headers.get("Accept-Language"))

        explicit = (
            request.GET.get("lang") or request.headers.get("X-Language") or accept
        )
        if explicit:
            django_language = activate_language(explicit)
        else:
            # LocaleMiddleware já pode ter ativado via cookie / Accept-Language.
            from django.utils import translation

            product = from_django_language(translation.get_language())
            django_language = activate_language(product)

        request.LANGUAGE_CODE = django_language
        request.pdl_language = resolve_language(
            explicit or from_django_language(django_language)
        )
        response = self.get_response(request)
        response.setdefault("Content-Language", django_language)
        return response


class ObservabilityMiddleware:
    """Record structured HTTP access events and persistent staff write audits.

    Request bodies, cookies and authorization headers are intentionally excluded. Audit failures
    never replace the response that was already produced for the user.
    """

    _write_methods = frozenset({"POST", "PUT", "PATCH", "DELETE"})
    _staff_prefix = "/api/v1/staff/"

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        started_at = perf_counter()
        response = self.get_response(request)
        duration_ms = round((perf_counter() - started_at) * 1000, 2)
        status_code = response.status_code
        level = logging.WARNING if status_code >= 400 else logging.INFO
        extra = {
            "event": "http.request",
            "http_method": request.method,
            "http_path": self._route(request),
            "http_status": status_code,
            "duration_ms": duration_ms,
            "user_id": self._user_id(request),
        }
        if status_code >= 400:
            extra.update(self._error_context(response))
        logger.log(level, "HTTP request completed", extra=extra)
        if status_code == 429:
            self._log_throttle(request, duration_ms)
        self._audit_staff_write(request, response)
        return response

    @staticmethod
    def _user_id(request) -> str | None:
        user = getattr(request, "user", None)
        return str(user.pk) if getattr(user, "is_authenticated", False) else None

    @staticmethod
    def _route(request) -> str:
        match = getattr(request, "resolver_match", None)
        route = getattr(match, "route", "")
        return f"/{route}" if route else request.path_info

    def _log_throttle(self, request, duration_ms) -> None:
        """Emit a structured event when a request is rate-limited (429)."""

        from common.client_ip import extract_client_ip

        logger.warning(
            "Rate limited request",
            extra={
                "event": "http.throttle",
                "http_method": request.method,
                "http_path": self._route(request),
                "http_status": 429,
                "duration_ms": duration_ms,
                "user_id": self._user_id(request),
                "ip_address": extract_client_ip(request),
            },
        )

    @staticmethod
    def _error_context(response) -> dict:
        """Expose the public error code of a failed API response so 4xx logs are diagnosable.

        Only the stable ``error_code``, the public ``message`` and the names of invalid fields
        are logged; field values from ``details`` never leave the response.
        """

        data = getattr(response, "data", None)
        if not isinstance(data, Mapping):
            return {}
        context = {}
        if isinstance(data.get("error_code"), str):
            context["error_code"] = data["error_code"]
        if isinstance(data.get("message"), str):
            context["error_message"] = data["message"][:300]
        details = data.get("details")
        if isinstance(details, Mapping) and details:
            context["error_fields"] = sorted(str(key) for key in details)[:20]
        return context

    def _audit_staff_write(self, request, response) -> None:
        if (
            request.method not in self._write_methods
            or not request.path_info.startswith(self._staff_prefix)
        ):
            return
        user = getattr(request, "user", None)
        if not getattr(user, "is_authenticated", False) or not (
            getattr(user, "is_staff", False) or getattr(user, "is_staff_member", False)
        ):
            return
        try:
            from apps.staff.infrastructure.models import AuditLog

            match = getattr(request, "resolver_match", None)
            view_name = getattr(match, "view_name", "") or "staff-api"
            route_kwargs = getattr(match, "kwargs", {}) or {}
            target_id = next(
                (
                    str(value)
                    for key, value in route_kwargs.items()
                    if key.endswith(("_id", "_uuid"))
                ),
                "",
            )
            AuditLog.objects.create(
                actor=user,
                action=f"{view_name}:{request.method.lower()}"[:80],
                request_id=getattr(request, "request_id", ""),
                ip_address=self._client_ip(request),
                method=request.method,
                path=request.path_info,
                status_code=response.status_code,
                target_type=view_name,
                target_id=target_id,
                payload={
                    "outcome": "success" if response.status_code < 400 else "failure"
                },
            )
        except Exception:
            logger.exception("Failed to persist staff audit event")

    @staticmethod
    def _client_ip(request) -> str | None:
        from common.client_ip import extract_client_ip

        return extract_client_ip(request)


class DependencyInjectionMiddleware:
    """Abre um container filho por requisição e o expõe em request.container.

    As views resolvem serviços SCOPED nesse filho, evitando compartilhar instâncias entre
    requisições. Ao terminar, inclusive em caso de exceção, remove a referência do request; não
    chama métodos de descarte dos serviços.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        request.container = DependencyInjection.root().create_scope()
        try:
            return self.get_response(request)
        finally:
            request.container = None


class IntegrationOverlayMiddleware:
    """Hot-apply: se a revisão de integrações no cache mudou, reaplica o overlay nos settings.

    Roda só em rotas ``/api/`` para manter o custo baixo. Falhas são ignoradas (boot sem
    migration, cache indisponível). Prefere o container da requisição quando disponível.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.path_info.startswith("/api/"):
            try:
                from apps.staff.domain.integrations import IRuntimeSettingsApplier
                from apps.staff.infrastructure.integrations import (
                    DjangoRuntimeSettingsApplier,
                )
                from common.di.bootstrap import DependencyInjection

                container = getattr(request, "container", None)
                if container is not None and container.is_registered(IRuntimeSettingsApplier):
                    refreshed = container.resolve(IRuntimeSettingsApplier).refresh_if_stale()
                else:
                    refreshed = DjangoRuntimeSettingsApplier().refresh_if_stale()
                if refreshed and container is not None:
                    # O overlay pode ter recomposto o container (banco do jogo ligado pelo
                    # painel); esta requisição passa a usar a raiz nova.
                    request.container = DependencyInjection.root().create_scope()
            except Exception:  # noqa: BLE001, S110
                pass
        return self.get_response(request)


class ApiErrorContractMiddleware:
    """Uniformiza respostas de erro das rotas /api/ em JSON.

    Aplica ``build_error_payload`` a respostas não streaming com status >= 400, inclusive erros
    produzidos fora do DRF. Preserva status e request_id; ignora respostas de sucesso e rotas
    externas à API. Deve trabalhar junto com RequestIdMiddleware e com o exception handler do
    DRF.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        if response.status_code < 400 or not request.path_info.startswith("/api/"):
            return response
        if getattr(response, "streaming", False):
            return response
        try:
            data = self._response_data(response)
            payload = build_error_payload(
                data,
                status_code=response.status_code,
                request_id=getattr(request, "request_id", None),
            )
            response.data = payload
            response.content = json.dumps(
                payload,
                cls=DjangoJSONEncoder,
                ensure_ascii=False,
                separators=(",", ":"),
            ).encode("utf-8")
            response["Content-Type"] = "application/json; charset=utf-8"
            if response.has_header("Content-Length"):
                del response["Content-Length"]
        except Exception:
            logger.exception(
                "Falha ao aplicar contrato de erro request_id=%s path=%s",
                getattr(request, "request_id", ""),
                request.path_info,
            )
        return response

    @staticmethod
    def _response_data(response):
        data = getattr(response, "data", None)
        if data is not None:
            return data
        content_type = response.get("Content-Type", "")
        if "application/json" not in content_type:
            return None
        try:
            return json.loads(response.content.decode("utf-8") or "null")
        except ValueError, UnicodeDecodeError:
            return None
