from django.utils.translation import gettext_lazy
from drf_spectacular.utils import extend_schema
from rest_framework import serializers, status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from apps.vote.application.use_cases import (
    DeleteTopsiteUseCase,
    DiagnoseTopsiteInput,
    DiagnoseTopsiteUseCase,
    GetVoteConfigUseCase,
    ListVoteClaimsUseCase,
    SaveTopsiteInput,
    SaveTopsiteUseCase,
    SaveVoteSettingsUseCase,
)
from common.client_ip import extract_client_ip
from common.permissions import HasCapability
from common.views import InjectedAPIView


def _payload(request) -> dict:
    return request.data if isinstance(request.data, dict) else {}


class StaffVoteConfigView(InjectedAPIView):
    """Configuração do vote para a equipe: ajustes globais, topsites, catálogo e números.

    Implementa GET e PUT; controle de acesso: [IsAuthenticated, HasCapability] com
    ``games.view``/``games.manage``.
    """

    permission_classes = [IsAuthenticated, HasCapability]
    required_capabilities = {"GET": "games.view", "PUT": "games.manage"}

    @extend_schema(
        tags=["Staff - Votos"],
        summary=gettext_lazy("Configuração de votos"),
        description=gettext_lazy("Ajustes globais, topsites configurados, catálogo de provedores e contagem de votos."),
    )
    def get(self, request):
        return Response(self.resolve(GetVoteConfigUseCase).execute(None))

    @extend_schema(
        tags=["Staff - Votos"],
        summary=gettext_lazy("Salvar ajustes de votos"),
        description=gettext_lazy("Grava entrega, trava por IP, tempo limite, combo e ranking do sistema de votos."),
    )
    def put(self, request):
        return Response(self.resolve(SaveVoteSettingsUseCase).execute(_payload(request)))


class StaffTopsiteListView(InjectedAPIView):
    """Cria topsites. Controle de acesso: [IsAuthenticated, HasCapability] com ``games.manage``."""

    permission_classes = [IsAuthenticated, HasCapability]
    required_capabilities = {"POST": "games.manage"}

    @extend_schema(
        tags=["Staff - Votos"],
        summary=gettext_lazy("Criar topsite"),
        description=gettext_lazy("Cadastra um topsite com provedor, credenciais, intervalo e recompensas."),
    )
    def post(self, request):
        return Response(
            self.resolve(SaveTopsiteUseCase).execute(SaveTopsiteInput(values=_payload(request))),
            status=status.HTTP_201_CREATED,
        )


class StaffTopsiteDetailView(InjectedAPIView):
    """Edita ou remove um topsite. Controle de acesso: ``games.manage``."""

    permission_classes = [IsAuthenticated, HasCapability]
    required_capabilities = {"PATCH": "games.manage", "DELETE": "games.manage"}

    @extend_schema(
        tags=["Staff - Votos"],
        summary=gettext_lazy("Editar topsite"),
        description=gettext_lazy("Atualiza os campos informados; chave de API vazia mantém a atual."),
    )
    def patch(self, request, topsite_id):
        return Response(
            self.resolve(SaveTopsiteUseCase).execute(SaveTopsiteInput(values=_payload(request), topsite_id=topsite_id))
        )

    @extend_schema(
        tags=["Staff - Votos"],
        summary=gettext_lazy("Remover topsite"),
        description=gettext_lazy("Remove o topsite e preserva o histórico de resgates."),
    )
    def delete(self, request, topsite_id):
        self.resolve(DeleteTopsiteUseCase).execute(topsite_id)
        return Response(status=status.HTTP_204_NO_CONTENT)


class TopsiteDiagnoseSerializer(serializers.Serializer):
    """IP usado na conferência de diagnóstico; vazio usa o IP de quem testa."""

    ip = serializers.IPAddressField(required=False, allow_blank=True, default="")


class StaffTopsiteDiagnoseView(InjectedAPIView):
    """Executa a conferência real no topsite sem conceder recompensas.

    Controle de acesso: ``games.manage``. Útil para validar provedor, chave e padrão de sucesso.
    """

    permission_classes = [IsAuthenticated, HasCapability]
    required_capabilities = {"POST": "games.manage"}

    @extend_schema(
        tags=["Staff - Votos"],
        summary=gettext_lazy("Testar topsite"),
        description=gettext_lazy("Consulta a API do topsite com um IP e mostra a leitura, sem conceder recompensas."),
        request=TopsiteDiagnoseSerializer,
    )
    def post(self, request, topsite_id):
        serializer = TopsiteDiagnoseSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        ip = serializer.validated_data["ip"] or extract_client_ip(request) or ""
        return Response(
            self.resolve(DiagnoseTopsiteUseCase).execute(
                DiagnoseTopsiteInput(topsite_id=topsite_id, ip=ip, user_id=request.user.id)
            )
        )


class StaffVoteClaimsView(InjectedAPIView):
    """Últimos resgates de voto para auditoria. Controle de acesso: ``games.view``."""

    permission_classes = [IsAuthenticated, HasCapability]
    required_capabilities = {"GET": "games.view"}

    @extend_schema(
        tags=["Staff - Votos"],
        summary=gettext_lazy("Resgates de voto"),
        description=gettext_lazy("Lista os últimos resgates com usuário, topsite, IP e recompensas."),
    )
    def get(self, request):
        return Response({"results": self.resolve(ListVoteClaimsUseCase).execute(request.query_params.get("q", ""))})
