# Sistema de votos (vote reward)

[← Índice](../README.md) · [Fonte única](../projeto/fonte-unica.md) · [Programas e recompensas](programas-e-recompensas.md)

> **Atualizado:** 6 de dezembro de 2026

O jogador vota nos topsites do servidor e resgata uma recompensa por topsite a
cada intervalo, como no vote reward clássico de Lineage 2. O painel só entrega
depois que a API do topsite confirma o voto.

## Para o jogador (`/panel/vote`)

1. Clica em **Votar agora** no cartão do topsite; o site abre em outra aba.
2. Vota no topsite e volta ao painel.
3. Clica em **Resgatar recompensa**. O painel consulta a API do topsite e, com o
   voto confirmado, entrega os itens.

Cada cartão mostra as recompensas (com a chance de cada uma, quando menor que
100%), o contador regressivo até o próximo voto e o progresso da recarga. A página
também mostra o combo (bônus por votar em todos os topsites dentro de uma janela),
o ranking mensal de votantes e o histórico dos últimos resgates.

Na entrega **Bag do painel**, os itens vão para a bag e o jogador os envia ao
personagem quando quiser. Na entrega **Direto no personagem**, o jogador escolhe
um personagem das suas contas e os itens entram pela fila de entrega do jogo
(`items_delayed`/`webshop_deliveries`, conforme o servidor). Fichas e saldo
sempre vão para a carteira.

## Para a equipe (`/panel/admin/vote`)

A permissão é a mesma dos jogos (`games.view` para consultar e `games.manage`
para alterar). A página tem três abas.

**Topsites.** Escolha o topsite do catálogo, preencha só os campos que ele pede
e configure as recompensas. Cada topsite tem nome, ordem, banner, intervalo entre
votos (1 a 168 h), recompensas com chance (1 a 100%) e liga/desliga. A chave de
API é guardada cifrada e nunca volta para a tela; deixe o campo vazio para
mantê-la. O cartão do topsite avisa o que falta configurar e mostra os votos de
hoje, do mês e o total.

O botão **Testar API** consulta o topsite com o IP informado (vazio usa o seu) e
mostra a URL chamada (com a chave mascarada), o status HTTP, a resposta e se o
voto foi reconhecido. Use-o antes de ativar cada topsite.

**Ajustes gerais.** Liga/desliga o sistema, define a entrega (bag ou personagem),
a trava por IP, o tempo limite da consulta, o combo (janela e recompensas) e o
tamanho do ranking mensal.

**Resgates.** Auditoria dos últimos resgates com usuário, topsite, IP, destino e
recompensas, com busca por usuário, topsite, personagem ou IP.

## Topsites do catálogo

| Topsite | Confere por | Campos |
| --- | --- | --- |
| Top L2JBrasil | identificador do jogador no link (`player_id`) | usuário no topsite |
| L2Topzone | IP | chave de API |
| Hopzone.net | IP | chave de API |
| L2Votes | IP | chave de API |
| L2Top.co | IP | ID do servidor |
| HotServers | IP | chave de API, ID do servidor |
| L2RankZone | IP | chave de API |
| L2Network | IP | usuário no topsite |
| Top 4TeamBR | IP | usuário no topsite, chave de API (enviada como `Authorization: Bearer`) |
| Personalizado | IP ou `player_id` | URLs e padrão próprios |

Situação conferida em dezembro de 2026, abrindo cada site:

| Topsite | Link de voto | API de conferência |
| --- | --- | --- |
| Top L2JBrasil | ok | ok |
| L2Topzone | ok (o site exige login para votar) | bloqueada pelo Cloudflare no teste; mantida |
| Hopzone.net | corrigido para `/site/vote/<ID>/1` | ok |
| L2Votes | corrigido para `www.l2votes.com/vote/<ID>` | ok |
| L2Top.co | ok | ok |
| HotServers | corrigido para `/l2-servers/server-<ID>/vote` | rota não respondeu com chave inválida; formato do guia oficial |
| L2RankZone | corrigido para `/lineage2-servers/server/<ID>/vote` | ok |
| L2Network | ok | ok |
| Top 4TeamBR | ok | trocada para `api.php` com chave (a antiga devolvia a página de voto) |

Hopzone.eu, iTopZ e L2 TopGameServer saíram do catálogo na 2.10.1: o primeiro está
fora do ar, o segundo redireciona a lista de servidores para fora do site e o terceiro
bloqueia o acesso pelo Cloudflare. Topsites já cadastrados com eles ficam inativos e
passam para **Personalizado**. Para manter algum, informe as URLs em **Avançado**.

Use **Testar API** depois de configurar: ele mostra a resposta real do topsite.

A L2JBrasil usa o fluxo oficial do sistema de votos da ICPNetwork: o link de voto
leva um `player_id` exclusivo do jogador (HMAC do usuário com o topsite) e a
conferência usa `votesystem/?hours=…&player_id=…&username=…&type=json`. Os
demais conferem pelo IP do jogador.

No Hopzone.net, o link de voto é `https://l2.hopzone.net/site/vote/<ID>/1`. Em
**ID do servidor** vale `107905`, `107905/1` ou o link inteiro da página de voto.
A conferência usa `api.hopzone.net/lineage2/vote?token=…&ip_address=…`. O endpoint
`/lineage2/votes` (no plural) devolve só o total do servidor e não serve para
conferir um jogador.

> **Atenção:** os formatos de URL e de resposta foram levantados de
> implementações públicas da comunidade, não da documentação oficial de cada
> topsite. Confira cada um com **Testar API** antes de ativar. Se o topsite
> mudar o formato, ajuste em **Avançado**: link de voto, URL de conferência e
> padrão de sucesso, sem alterar código.

### URLs e padrão de sucesso personalizados

Em **Avançado**, os campos vazios usam o padrão do topsite. As URLs aceitam os
marcadores `{api_key}`, `{server_id}`, `{username}`, `{ip}`, `{player_id}` e
`{hours}`, sempre codificados para a URL.

Uma URL de conferência personalizada precisa identificar o jogador com `{ip}` ou
`{player_id}`. Sem isso o painel recusa salvar, porque a API responderia pelo
servidor inteiro e o voto nunca seria confirmado. Quando a API devolve um erro
(por exemplo `{"status": "error", "error": "Invalid token"}`), o jogador vê que a
conferência está indisponível, não que o voto não foi encontrado.

O padrão de sucesso aceita:

- `json:caminho=valor`, por exemplo `json:result.isVoted=true`;
- uma expressão regular procurada no corpo da resposta, por exemplo `^TRUE$`.

Sem padrão, o painel reconhece as respostas usuais (`true`, `1`, `voted`,
`isVoted`, `status`) em JSON ou texto.

## Voto contado no topsite, mas o painel não confirma

Nos topsites que conferem por IP, o painel precisa enxergar o mesmo IP com que o
jogador votou. Para conferir, vote e use **Testar API** com o campo de IP vazio: a
URL mostrada traz o IP que o painel enxerga, que deve ser igual ao de
[api.ipify.org](https://api.ipify.org) no mesmo navegador.

- Se aparecer um IP do Cloudflare (`104.16.x`–`104.31.x`, `172.64.x`–`172.71.x`,
  `162.158.x`...) ou um IP interno (`172.18.x`, `10.x`), atualize o painel. Desde a
  2.10.2 esses saltos são pulados automaticamente. Para outro CDN ou balanceador
  com IP público, liste as faixas em `TRUSTED_PROXY_CIDRS`.
- Se o painel enxerga IPv6 e o topsite registrou IPv4 (ou o contrário), o voto não
  bate. O jogador vê o IP conferido na mensagem de erro.
- Cada recusa fica no log do backend como `vote.check_refused`, com IP, status
  HTTP e resposta do topsite (chave mascarada):
  `docker compose logs backend | grep vote.check_refused`.

## Regras e proteção contra abuso

- Um resgate por conta em cada topsite a cada intervalo.
- Com a trava por IP ligada, um resgate por IP em cada topsite a cada intervalo,
  mesmo em contas diferentes.
- O intervalo e a trava são conferidos de novo dentro da transação, com a conta
  bloqueada, para impedir resgates duplicados em cliques simultâneos.
- O resgate tem limite de 12 tentativas por minuto (`vote_claim`).
- A consulta ao topsite tem tempo limite e lê no máximo 64 KB da resposta. Topsite
  fora do ar devolve erro 502 sem consumir o voto.
- Na entrega no personagem, o painel confere se o personagem pertence ao jogador
  e se pode receber online; a entrega é o último passo da transação.

## Recursos

- `vote`: liga/desliga a página e a API do jogador (central de recursos, categoria
  Jogos).
- `vote-claim`: liga/desliga só o resgate, mantendo a página visível.

## API

| Método | Rota | Uso |
| --- | --- | --- |
| GET | `/api/v1/customer/vote/` | Painel do jogador |
| POST | `/api/v1/customer/vote/<id>/claim/` | Resgate (`login` e `char_id` na entrega no personagem) |
| GET/PUT | `/api/v1/staff/vote/` | Configuração e ajustes gerais |
| POST | `/api/v1/staff/vote/topsites/` | Novo topsite |
| PATCH/DELETE | `/api/v1/staff/vote/topsites/<id>/` | Editar ou excluir |
| POST | `/api/v1/staff/vote/topsites/<id>/test/` | Testar a API do topsite |
| GET | `/api/v1/staff/vote/claims/?q=` | Auditoria de resgates |

Códigos de erro: `VOTE_DISABLED` (403), `VOTE_COOLDOWN` (409, com
`next_vote_at`), `VOTE_IP_IN_USE` (409), `VOTE_NOT_CONFIRMED` (400) e
`VOTE_CHECK_UNAVAILABLE` (502).

## Testes

`apps/vote/tests/test_topsites.py` cobre o catálogo, a montagem das URLs e a
leitura das respostas. `apps/vote/tests/test_vote_api.py` cobre o resgate,
intervalo, trava por IP, chance, combo, entrega no personagem, configurador,
teste da API e i18n. No frontend, `VotePage.test.tsx` e `AdminVotePage.test.tsx`
cobrem a página do jogador e o configurador.
