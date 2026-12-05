from django.utils.translation import gettext_lazy
from drf_spectacular.utils import extend_schema
from rest_framework import serializers
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import UserRateThrottle

from apps.vote.application.use_cases import (
    ClaimVoteInput,
    ClaimVoteUseCase,
    GetVotePanelUseCase,
    VoteActor,
)
from common.client_ip import extract_client_ip
from common.views import InjectedAPIView


def vote_actor(request) -> VoteActor:
    """Ator do vote: identidade da sessão e IP confiável segundo os proxies configurados."""

    return VoteActor(
        user_id=request.user.id,
        username=request.user.username,
        ip=extract_client_ip(request),
    )


class VoteClaimRateThrottle(UserRateThrottle):
    """Limita tentativas de resgate por usuário (escopo ``vote_claim``)."""

    scope = "vote_claim"


class VoteClaimSerializer(serializers.Serializer):
    """Personagem de destino; só obrigatório quando a entrega é no jogo."""

    login = serializers.CharField(required=False, allow_blank=True, default="", max_length=45)
    char_id = serializers.IntegerField(required=False, default=0, min_value=0)


class VotePanelView(InjectedAPIView):
    """Página de votos do jogador: topsites, intervalos, combo, ranking e histórico.

    Implementa GET; registre ``as_view()`` nas URLs do módulo. Controle de acesso declarado:
    [IsAuthenticated].
    """

    permission_classes = [IsAuthenticated]

    @extend_schema(
        tags=["Votos"],
        summary=gettext_lazy("Painel de votos"),
        description=gettext_lazy("Lista os topsites ativos com intervalo, recompensas, combo, ranking e histórico do jogador."),
    )
    def get(self, request):
        return Response(self.resolve(GetVotePanelUseCase).execute(vote_actor(request)))


class VoteClaimView(InjectedAPIView):
    """Confere o voto no topsite e entrega a recompensa uma vez por intervalo.

    Implementa POST; registre ``as_view()`` nas URLs do módulo. Controle de acesso declarado:
    [IsAuthenticated]; limitado pelo escopo ``vote_claim``.
    """

    permission_classes = [IsAuthenticated]
    throttle_classes = [VoteClaimRateThrottle]

    @extend_schema(
        tags=["Votos"],
        summary=gettext_lazy("Resgatar voto"),
        description=gettext_lazy("Confere o voto no topsite pelo IP ou identificador do jogador e entrega a recompensa."),
        request=VoteClaimSerializer,
    )
    def post(self, request, topsite_id):
        serializer = VoteClaimSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        return Response(
            self.resolve(ClaimVoteUseCase).execute(
                ClaimVoteInput(
                    actor=vote_actor(request),
                    topsite_id=topsite_id,
                    login=data["login"],
                    char_id=data["char_id"],
                )
            )
        )
