# Programas, comércio e recompensas

[← Índice](../README.md) · [Fonte única](../projeto/fonte-unica.md) · [Economia](economia-jogador.md)

> **Atualizado:** 12 de outubro de 2026

Clãs e rede social permanecem fora do escopo. O registro de homologação inicial
está em [histórico 2026-09-02](../historico/2026-09-02-validacao.md) — não
substitui o comportamento atual deste guia.

## Candidaturas e vitrine de apoiadores/afiliados

A landing de todos os templates mostra os apoiadores aprovados e o botão
**Solicitar parceria**. O candidato entra ou cria a conta e continua em
`/panel/supporters`, onde envia nome público, canal, apresentação e imagem
opcional. O cadastro começa pendente; repetições mantêm um único perfil por
conta. A equipe aprova ou rejeita em `/panel/admin/supporters`. Enquanto aguarda,
o candidato acompanha o estado e o parecer no painel. Sem aprovados, a chamada
continua disponível para receber as primeiras candidaturas.

A vitrine usa a moldura das seções inferiores da home do pacote ativo
(`css/pages/home-extras.css`): título com kicker, cartões `.home-supporter` no
mesmo recorte dos cartões de clã (brasão com a inicial quando não há imagem),
caixa `.home-empty` para o vazio e botões com `appearance="image"`. Um pacote
pode remapear essa folha para mudar o visual sem tocar no componente.

Em **Admin → Apoiadores e comissões → Exibição e candidaturas**, o administrador
controla o programa e seus recursos:

- `supporters`: liga/desliga o programa, suas rotas e entradas públicas.
- `supporters-public`: mostra/oculta a vitrine e a chamada na landing/rodapé.
- `supporters-apply`: abre/fecha candidaturas, preservando a vitrine quando ativa.

Os controles também estão na central de recursos. Ocultar a vitrine não apaga
cadastros, cupons, comissões ou repasses; candidaturas e consulta pública podem
ser controladas separadamente. A vitrine consulta `GET /api/v1/public/supporters/`
e publica apenas ID, nome público, canal e imagem de cadastros aprovados. Nunca
expõe e-mail, usuário, notas de revisão ou condições de comissão. O acesso direto
à API também respeita os recursos; esconder somente o HTML não é a proteção.

Validação: `test_public_supporters.py` cobre privacidade, estados, desativação,
autenticação e repetição. `PublicSupporters.test.tsx` cobre a regressão da faixa
antiga, a moldura de seção do tema, candidatura, vazio, carregamento, erro e controles administrativos;
os testes de login/cadastro verificam o retorno ao formulário.

## Onde gerenciar

| Módulo | Jogador/site | Administração |
| --- | --- | --- |
| Apoiadores e comissões | `/panel/supporters` | `/panel/admin/supporters` |
| Roadmap e detalhes | `/roadmap` | `/panel/admin/roadmap` (rich text e PT/EN/ES) |
| Disponibilidade de módulos | Navegação e bloqueio da API | `/panel/admin/resources` |
| Conta L2, perfil e progresso | `/panel/accounts`, `/panel/profile`, `/panel` (nível, conquistas e prêmios da conta) | Controle de recursos; Moderação em `/panel/admin/moderation` |
| Avisos, atendimento e ajuda | sino da barra superior, `/panel/help` (Atendimento só pela Ajuda) | `/panel/admin/notifications`, `/panel/admin/support` |
| Conteúdo público do site | Rankings, lojas do jogo, notícias, wiki, FAQ, downloads, calendário | `/panel/admin/news`, `/panel/admin/wiki`, `/panel/admin/faq`, `/panel/admin/downloads`, `/panel/admin/calendar` (notícias, calendário, FAQ, wiki e roadmap em PT/EN/ES) |
| Carteira ↔ jogo | `/panel/wallet/game` | Configuração da moeda + integração Lineage |
| Pacotes, cupons, bônus e histórico | `/panel/shop` (hall, vitrine, carrinho e recibos clicáveis do histórico com arte `--theme-art-shop-*`) | Itens e pacotes em `/panel/admin/shop` (com **Preencher catálogo low grade**); cupons em `/panel/admin/commerce` |
| Passe, bônus diário, caça do dia e rankings | `/panel/rewards` | `/panel/admin/rewards` (missões da caça em `hunt-quests`; **Preencher passe low rate** cria 30 níveis livres e premium, missões, trocas e marcos) |
| Lojas offline do jogo | `/stores` | Consulta somente leitura; SQL opcional por dialeto |
| Minigames (roleta, baús, dados, pesca, arena) | `/panel/games` | `/panel/admin/games` (ligar/desligar, **Configurar** por jogo e **Configurar todos**) |
| Pesca, iscas e coleção | `/panel/games?tab=fishing` | `/panel/admin/rewards` |

A pescaria tem uma única interface em Jogos (`Pescaria`), incluindo vara, experiência, iscas, coleção e últimos lançamentos. Nomes e descrições de iscas e peixes seguem o idioma da SPA (`X-Language` / campos `*_en` / `*_es`; vazio volta ao português). Pescar gasta 1 isca (comum ou uma das duas encantadas). Fichas só compram **isca comum** (**1 ficha = 10**). Isca do aprendiz custa **3 comuns**; isca encantada custa **8 comuns**. O endereço antigo `/panel/rewards?tab=fishing` redireciona para a aba Pescaria em Jogos, sem alterar o progresso. O lago mostra cardume em pixel art com esteiras, cáusticas e bolhas; o lançamento cai a boia com impacto e anéis, a fisgada afunda a linha e o peixe aparece no centro do lago com spray e brilho (ou foge) e some em seguida (`images/games/fish-*.webp`). A vara visível no lago e no HUD sobe com o nível (junco → divina, `images/games/rod-{1-10}.webp`); a isca pinta a boia, a linha e o ritmo do palco (comum, aprendiz ou encantada). A tela segue o módulo dos outros jogos: o lago vai de ponta a ponta; HUD (vara, XP até o próximo nível e estoque) e o cais em dois painéis (iscas com quantidade e células; lançar com a isca da linha) ficam no mesmo cartão. Cada quadro escolhe a isca da linha (marcada «Na linha») e mostra nome, bônus e custo à vista; **Obter** repõe aquele tipo, sem depender de hover. Um «?» explica vara, iscas e coleção. À direita, os últimos lances. A coleção fica embaixo. A coleção usa as mesmas artes, em duas colunas de raridade (comum e raro à esquerda; épico, lendário e divino à direita); espécies novas caem na sprite da faixa. O lago tem
doze espécies: peixes reais do Brasil e três criaturas que não existem (Koi Etéreo,
Boiúna e Serafim de Eva). As duas últimas são **divinas** — rara fisgada, vara alta
e prêmio maior.

`/panel/games` usa arte do tema ativo (`images/games/*`, tokens `--theme-art-games-*`) e anima o palco de cada minigame (tambor da roleta, abertura de baú, mesa da taverna, lago e combate). O saldo de fichas do cabeçalho acompanha o gasto e o crédito em qualquer aba, sem F5. Os nomes de vitrine são **Roda da Fortuna**, **Baús Encantados**, **Mesa da Taverna**, **Pescaria** e **Arena das Feras**. Pacotes podem remapear esses arquivos no mapa `assets` sem alterar o HTML. A **Arena das Feras** divide o card em duas colunas: à esquerda, a forja (fragmentos e Encantar) e a lista de **dez feras** (Keltir, Wolf, Goblin, Orc, Lizardman, Ant Recruit, Werewolf, Ogre, Drake e Death Knight) e da **Queen Ant** como chefe, cada uma com retrato próprio (`images/games/monster-*.webp`); à direita, um palco só para o combate (lutador, retrato da fera, barras, golpes e o resultado). O cabeçalho mostra o encante atual ao lado da trilha até +10. Encantar abre um modal que simula a tentativa e só então revela vitória ou derrota (explosão dourada no acerto, cinzas na falha e celebração extra no +10), sem toast. O +10 não zera a arma: destrava o chefe e deixa Lutar cinza nas outras feras; só vencer a Queen Ant entrega 250k Adena e reinicia o encante. A arma do palco e do modal usa sprites de +0 a +10 (`images/games/sword-*.webp`), com a luz do encante no estilo Lineage. No celular o palco sobe para não perder a animação. O confronto preenche o palco (chão, colunas, raios, golpes e barras) até o tempo mínimo e só então revela vitória ou derrota, sem toast. Encante acima do requerimento da fera vence sempre; no mesmo encante a luta ainda pode ser perdida, mas a vitória é bem mais comum porque cada combate gasta ficha. O chefe é um duelo de HP no servidor — **Lutar** gasta a ficha e **Golpear** (ou Espaço) resolve dano e crítico; a Queen Ant responde se ainda estiver de pé. A vitória abre um modal com fogos, arma +10, fragmentos da corrida, críticos, dano e o prêmio; a forja volta a +0 e 0 fragmentos. `--theme-art-games-arena` aceita textura opcional de fundo. A **Mesa da Taverna** é palco CSS: feltro com cubo de dado 3D (seis faces; o resultado só aparece depois do tombo, de frente, com brilho de escolha; alguns segundos depois o cubo volta ao repouso) e caça-níquel com símbolos esmaltados no mesmo desenho das conquistas, giro em sequência (os nomes sob os cilindros giram com a fita e só revelam o resultado quando ela para) e, nas colunas de jogo, as regras do dado (par/ímpar/alto/baixo · 2×) e dos cilindros (três iguais 10×, par 2×, sem combinação não paga). Vitória e derrota abrem um modal de vidro (mesa escurecida, lavado e anel únicos) em ouro ou alerta, sem toast nem partículas. `--theme-art-games-chance-felt` e `--theme-art-games-chance-cabinet` aceitam textura opcional. A roleta pede o giro na hora: o palco fica no centro vertical do card, com raios e partículas em movimento no fundo da roda. O tambor, a janela de seleção e os efeitos (fogos no acerto, tremor no erro) ficam no miolo. O tambor começa rápido, desacelera perto do fim e só revela o item no miolo após a animação, sem toast. Se a roda não parar em prêmio, o círculo fica vermelho, treme e mostra um X. O card do bônus diário, ao lado, explica como a roda funciona e traz dicas (fichas, chance de falha, inventário e o resgate diário em reais).

Os **Baús Encantados** funcionam diferente da roleta: o **item em mira é sempre lendário** e já está em um dos pacotes. O título da aba tem um atalho “?” que abre o passo a passo (mira, compra, abrir e resetar). Quem compra leva o item se abrir todos — a sorte só decide se sai no primeiro ou no último. A compra do baú é em reais e libera de **20 a 50 pacotes** (comum → lendário); **abrir** um pacote consome 1 ficha. Resetar só vale depois de abrir pelo menos um pacote e pede confirmação; um baú intacto não pode ser rerolado. Os outros pacotes saem só do catálogo do tier (sem outro lendário). O baú do card treme e, em seguida, um modal no centro troca os frames (fechado → entreaberto → aberto) e revela o item centralizado sob o baú aberto, sem toast. Sem fichas, a tela abre um modal de vitrine para comprar (pacotes, total em reais; 1 ficha = R$ 1 da carteira) em vez de só avisar saldo insuficiente. Se o pacote for o da mira, o fundo do modal muda para um lavado dourado-violeta com partículas e faixas em movimento. O autoconfig põe uma mira lendária **diferente** em cada baú, no estilo low rate: Blessed Enchant Weapon A no comum, Armor S no raro, Weapon S no épico e Ring of Baium no lendário. O resto do catálogo é stack Interlude do tier (Adena, soulshot, poção, SoE, crystal, encant D–A, Gold Bar, Coin of Luck). A arte do baú é pixel art da paleta do painel (`images/games/box-*.webp`), não foto.

A **Caça do dia** (`/panel/rewards?tab=hunt`) lê PvP, PK, tempo online e nível no personagem L2. O painel mostra o snapshot do personagem escolhido (nível, presença, PvP/PK e tempo online), o progresso de cada missão em barra e o resgate no mesmo chrome das missões do passe. No primeiro acesso do período (dia ou semana) o painel grava um snapshot; o progresso é a diferença até o valor ao vivo. O resgate entrega recompensas da bag/carteira uma vez por missão e período. Não exige logout. A staff edita as missões em `/panel/admin/rewards` (área Caça do dia), com nome/descrição PT/EN/ES.

As **Lojas do jogo** (`/stores`) listam private stores offline publicadas no servidor (`character_offline_trade`). A tela é pública e somente leitura: busca por item ou vendedor (com debounce de 300 ms) e filtro por tipo (venda, compra, pacote, craft). A lista Lineage fica em cache por 30 segundos no gateway. Cada tipo pinta o cartão (borda, selo, preço e retrato) com uma cor própria — ouro na venda, azul na compra, violeta no pacote e verde no craft — para o jogador reconhecer a loja de relance. Nas lojas de craft, receitas mostram o ícone do item produzido ao lado do pergaminho. Sem as consultas no catálogo SQL, a API devolve `available: false` e a SPA esconde o módulo.

O controle central em `/panel/admin/resources` oferece 25 módulos organizados por categoria (economia, jogos, conta, comunidade, comunicação e conteúdo). A tela usa o mesmo chrome de Jogos/Serviços (cartão, código, descrição e interruptor) e os nomes atuais do produto: **Pescaria**, **Caça do dia**, **Lojas do jogo** e **Nível e conquistas** (nível/XP no Painel, sem a rota `/panel/progress`). Desativar bloqueia os endpoints correspondentes e a tela; não apaga dados nem bloqueia a administração. Perfil e segurança de autenticação ficam acessíveis no menu conforme a política de cada módulo; Conta e segurança permanece sempre disponível. Os jogos continuam respeitando também suas configurações individuais.

Em `/panel/admin/games`, cada card abre um **configurador** (parâmetros +
catálogo jogável). **Preencher conteúdo** / **Configurar todos** aplica IDs
reais do XML Interlude em stacks de servidor **low rate** (Adena 50k–5M,
Soulshot NG/D/C, Spiritshot, poções, Blessed SoE/SoR, Crystal/Gemstone D,
Enchant Weapon/Armor D–B, Life Stone 46/61, Gold Bar, Coin of Luck e
Blessed Enchant Weapon S), com quantidade no prêmio da roleta, do baú e do
peixe. Não sobrescreve nomes customizados nem chaves de `settings` já
definidas; desativa sobras do catálogo antigo (unidade isolada e Necklace of
Valakas).
A operação é idempotente. Baús também têm **Configurar baús**, porque não
usam `GameConfig`.

Em `/panel/admin/shop`, o **configurador da loja** edita itens avulsos e
pacotes. **Preencher catálogo low grade** aplica IDs reais do XML Interlude
em stacks NG/D/C (Adena 1M–10M, soulshot/spiritshot NG–C, poções, SoE/SoR,
crystal/gemstone D–C, encantes D–C, Gold Bar e Coin of Luck) e monta
pacotes com desconto (iniciante, mago NG, farm D, PvP, encante D, C-Grade,
semanal e premium). Não sobrescreve preço, nome, ativação nem pacotes já
existentes com o mesmo nome. A operação é idempotente.

Em `/panel/admin/rewards`, **Preencher passe low rate** reaproveita a temporada
semente (`Temporada 1` → `Temporada Low Rate`) e monta **30 níveis** com pista
gratuita e premium (Adena, soulshot NG/D/C, poções, SoE/BSoE, crystal D,
encantes D–C, Gold Bar e Coin of Luck), mais missões diárias/semanais/da
temporada, trocas e marcos. XP 120 por nível; premium R$ 50. Não duplica
níveis nem prêmios já existentes; só troca XP e descrições do seed original.
Reabre a janela de 90 dias se a temporada semente já tiver expirado.
**Configurar todos** em `/panel/admin/games` também preenche o passe.

## Regras importantes

- A candidatura não permite autoaprovação. A aprovação atualiza o papel de jogador para apoiador sem substituir privilégios de equipe.
- Cupons possuem validade, percentual, limite de uso e vínculo opcional com apoiador aprovado. Um apoiador não utiliza o próprio cupom.
- A comissão é calculada sobre o saldo normal efetivamente pago, após desconto e descontado o bônus. A aprovação da solicitação credita a carteira uma única vez; a recusa libera as comissões para nova solicitação.
- O checkout compra itens e pacotes na mesma transação, preserva a composição histórica, entrega na bag e usa chave de idempotência. Alterar um pacote depois não altera compras anteriores.
- Missões contam eventos reais do período diário, semanal ou da temporada. Trocas consomem o item e encantamento exatos da bag. Marcos e prêmios só são resgatados uma vez. Resgate automático atende prêmios de nível, respeitando premium.
- A caça do dia mede o delta do personagem desde o snapshot do período (PvP, PK, tempo online ou nível). Cada missão resgata uma vez por período e usuário. Sem personagem acessível a lista vem vazia.
- Bônus sazonal usa o dia do calendário da temporada, não uma sequência pessoal de login. Um conjunto extra pode ser sorteado por peso. Sem temporada ativa, o bônus simples anterior permanece disponível. O limite é um resgate por data local.
- O lançamento consome 1 isca comum ou 1 das duas encantadas, não fichas. Fichas só compram isca comum (**1 ficha = 10**). Aprendiz e encantada saem das comuns (3 e 8). Sem isca no estoque a linha não sai. A isca é gasta mesmo quando o peixe escapa. Coleção registra capturas bem-sucedidas. Rankings de cada minigame ordenam resultados positivos e partidas.

## Integração da carteira

Consulte [Câmbio entre painel e jogo](../integracoes/cambio-painel-jogo.md) para preparação, recibos e retomada de operações.

## Desenvolvimento e validação

- [Ambiente de demonstração](../desenvolvimento/preview.md).
- [Testes e qualidade](../desenvolvimento/testes.md).
- [Registro de validação de 02/09/2026](../historico/2026-09-02-validacao.md).


## Micro-recursos

Em `/panel/admin/resources`, as seis categorias contêm módulos e subcategorias
recursivas. O catálogo possui **80 micro-recursos**, incluindo os três exemplos
iniciais. Cada interruptor salva a preferência da ação correspondente.

- `shop`: **Finalizar compras** (`shop-checkout`), **Pacotes da loja** (`shop-packages`), **Histórico de compras** (`shop-history`).
- `wallet`: **Comprar moedas** (`wallet-purchase`), **Transferir saldo** (`wallet-transfer`), **Câmbio com o jogo** (`wallet-game-exchange`), **Histórico financeiro** (`wallet-history`).
- `inventory`: **Retirar itens do jogo** (`inventory-withdraw`), **Enviar itens ao jogo** (`inventory-deposit`), **Transferir itens entre personagens** (`inventory-trade`), **Mover itens da bag para o baú** (`inventory-bag-transfer`).
- `marketplace`: **Anunciar vendas** (`marketplace-sell`), **Comprar anúncios** (`marketplace-buy`).
- `auction`: **Criar leilões** (`auction-create`), **Dar lances** (`auction-bid`).
- `games`: **Roda da Fortuna** (`games-roulette`), **Baús** (`games-boxes`), **Dados** (`games-dice`), **Slot Machine** (`games-slots`), **Arena e encantamento** (`games-economy`), **Comprar fichas** (`games-buy-tokens`), **Estatísticas dos jogos** (`games-statistics`).
- `games-boxes`: **Comprar e reiniciar baús** (`games-boxes-buy`), **Abrir baús** (`games-boxes-open`).
- `games-economy`: **Combater monstros** (`games-fight`), **Encantar arma** (`games-enchant`).
- `battle-pass`: **Comprar passe premium** (`battle-pass-premium`), **Resgatar recompensas de nível** (`battle-pass-claim`), **Resgatar missões** (`battle-pass-quests`), **Trocas do passe** (`battle-pass-exchanges`), **Resgatar marcos** (`battle-pass-milestones`), **Resgate automático** (`battle-pass-auto-claim`).
- `daily-bonus`: **Resgatar bônus diário** (`daily-bonus-claim`).
- `fishing`: **Lançar a vara** (`fishing-cast`), **Comprar iscas** (`fishing-buy-bait`).
- `hunt`: **Resgatar missões da caça** (`hunt-claim`).
- `accounts`: **Criar conta de jogo** (`accounts-register`), **Comprar vagas de contas** (`accounts-buy-slots`), **Alterar senha da conta de jogo** (`accounts-password`), **Desvincular conta de jogo** (`accounts-unlink`), **Alterar nome do personagem** (`accounts-nickname`), **Alterar gênero do personagem** (`accounts-sex`), **Destravar personagem** (`accounts-unstuck`), **Teleportar personagem** (`accounts-teleport`), **Alterar aparência** (`accounts-appearance`), **Limpar karma** (`accounts-clear-karma`), **Limpar PK** (`accounts-clear-pk`), **Consultar skills do personagem** (`accounts-skills`).
- `accounts-link`: **Vincular por login e senha** (`accounts-link-credentials`), **Vincular por e-mail** (`accounts-link-email`).
- `profile`: **Editar perfil e avatar** (`profile-edit`).
- `progress`: **Resgatar prêmios da conta** (`progress-claim-rewards`).
- `supporters`: **Candidatura e perfil de apoiador** (`supporters-apply`), **Apoiadores na landing e rodapé** (`supporters-public`), **Solicitar saque de comissões** (`supporters-payout`).
- `notifications`: **Notificações push** (`notifications-push`).
- `support`: **Abrir chamados** (`support-create`), **Responder chamados** (`support-reply`), **Encerrar e reabrir chamados** (`support-status`).
- `help`: **Conversar com o assistente** (`help-chat`), **Cuidados do Denkynho** (`help-pet`).
- `help-pet`: **Armário do Denkynho** (`help-wardrobe`).
- `news`: **Ler notícias completas** (`news-detail`).
- `wiki`: **Ler páginas da Wiki** (`wiki-detail`).
- `faq`: **FAQ no painel** (`faq-panel`).
- `roadmap`: **Detalhes do roadmap** (`roadmap-detail`).
- `rankings`: **Ranking PvP** (`rankings-pvp`), **Ranking PK** (`rankings-pk`), **Ranking Adena** (`rankings-adena`), **Ranking de clãs** (`rankings-clans`), **Ranking de nível** (`rankings-level`), **Ranking de tempo online** (`rankings-online`), **Olimpíadas** (`rankings-olympiad`), **Grand Bosses** (`rankings-grandboss`), **Raid Bosses** (`rankings-raidboss`), **Cerco aos castelos** (`rankings-siege`), **Buscar personagens** (`rankings-search`).

Também permanecem disponíveis os controles `accounts-link` (vinculação),
`accounts-create-character` (criação de personagem) e `progress-achievements`
(exibição das conquistas). A vinculação contém controles separados para
credenciais e e-mail; caixas e ajuda do mascote também possuem descendentes.

### Mostrar jogadores online e status do servidor

Em **Administração → Recursos → Conteúdo** (`/panel/admin/resources`), os controles
**Jogadores online** (`players-online`) e **Status do servidor** (`server-status`)
salvam preferências independentes. É possível exibir apenas um dos indicadores,
ambos ou nenhum. O controle de status abrange os indicadores dos servidores de jogo
e login do painel.

As preferências são aplicadas ao painel do jogador, à landing, aos rankings, às
Informações e ao conteúdo de Informações da Coming Soon. Os templates do catálogo
e o Club respeitam as mesmas preferências para estatísticas de tipo `online` e
`status`; as demais estatísticas do tema permanecem disponíveis. Habilitar um
indicador permite sua exibição nas seções configuradas pelo tema.

Os dois controles começam habilitados na migração `programs.0012`. A migração
preserva uma escolha já existente. Alterá-los exige `resources.manage`, usa os
interruptores compartilhados e atualiza o catálogo observado pela SPA. Enquanto o
catálogo está carregando ou indisponível, os indicadores ficam ocultos. Uma falha
ao salvar preserva a preferência anterior e permite tentar novamente.

Essas opções controlam apresentação. A API técnica de status conserva seu contrato;
as telas deixam de consultá-la quando nenhum indicador visível precisa dela. Quando
todos os indicadores de uma área estão ocultos, a área vazia também é removida.

Os testes cobrem migração e preservação de preferências, reversão isolada,
autorização, entradas inválidas, traduções EN/ES, alteração independente dos dois
controles, bloqueio de envio repetido e falha de gravação. A interação do painel,
landing e Club e os 20 templates do catálogo verificam a omissão dos indicadores.

### Herança e atualização

O catálogo público informa `parent_code`; `null` identifica um módulo principal.
Desativar qualquer ancestral bloqueia toda a sua cadeia de descendentes sem
alterar as preferências salvas. É possível preparar essas preferências enquanto
um ancestral está desligado. A administração permanece acessível para reativação.
Os controles novos começam habilitados nas migrações `programs.0008` e
`programs.0009`, que preservam registros e escolhas preexistentes.

A SPA compartilha o catálogo, oculta ações indisponíveis e filtra abas. Links
diretos também respeitam o controle; uma aba desativada usa a primeira disponível.
As alterações invalidam o cache e outras sessões consultam novamente o catálogo
a cada 30 segundos. Durante a carga ou falha do catálogo, os controles ficam
fechados. Os nomes e descrições estão disponíveis em português, inglês e espanhol.

### API e efeitos

A API responde HTTP 403 com `RESOURCE_DISABLED` antes de executar uma operação
desativada. A política distingue rota, método HTTP e ação do corpo quando várias
operações compartilham um endpoint, como missões, trocas, marcos e resgate automático
do passe. O bloqueio de uma operação não altera listagens ou ações irmãs.

Desativar novas compras de saldo preserva a consulta e confirmação de pedidos
existentes. Cancelamentos de anúncios e exclusão de inscrições push continuam
possíveis. Desativar detalhes de notícias ou wiki mantém os resumos disponíveis.
Desativar conquistas preserva nível, XP e recompensas, omitindo a coleção e seus
contadores. Desativar resgates do passe também suspende entregas automáticas
acionadas por XP, preservando a preferência do jogador para uma futura reativação.

Módulos exclusivamente de consulta, como downloads, calendário e lojas do jogo,
continuam usando o interruptor principal. Segurança da conta, consentimento,
exportação e exclusão dos próprios dados preservam suas políticas específicas.

### Cenários de validação

- Bloqueio direto dos 75 novos controles nas rotas reais, incluindo métodos e
  seleção da ação em JSON e formulário.
- Listagens e operações irmãs disponíveis quando somente uma ação está desligada.
- Hierarquia de três níveis, preservação de preferências e migração idempotente.
- Administração restrita à staff, reativação e catálogo traduzido.
- Resgate automático suspenso sem entrega de itens; reativação entrega uma única vez.
- SPA: carregamento, vazio, erro, contrato HTTP, interação, ocultação, abas e
  herança; interruptores administrativos impedem envios duplicados.

### Apresentação do controle de recursos

O resumo administrativo distingue módulos principais, micro-recursos e recursos efetivamente disponíveis, considerando todos os ancestrais. Cada categoria exibe a proporção de módulos ativos; cartões compactos usam cores da identidade do tema, indicação textual do estado e animações suaves. Listas com seis ou mais descendentes ocupam uma faixa inteira; grupos aninhados também usam linhas completas para evitar colunas excessivamente altas. Preferências dos filhos permanecem editáveis com o pai desligado. Validação: resumo com filho ativo sob pai inativo, traduções PT/EN/ES, alternância e bloqueio de repetição; conferir desktop, celular e movimento reduzido no navegador.
