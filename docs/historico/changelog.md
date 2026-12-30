# Changelog

[← Índice](../README.md) · [Fonte única](../projeto/fonte-unica.md)

> **Atualizado:** 30 de dezembro de 2026

Todas as mudanças relevantes do PDL PRO serão registradas neste arquivo.

O formato segue [Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/) e o projeto usa [Versionamento Semântico](https://semver.org/lang/pt-BR/).

## [2.15.1] - 2026-12-30

### Corrigido

- O clique do anúncio da Meta (`fbclid`/`fbc`) chega ao cadastro mesmo quando o visitante troca de página antes de aceitar os cookies, recarrega a página, volta de um login Google/Discord ou bloqueia o Pixel. O `fbc` usa a hora em que o clique chegou, vale por 90 dias e o `fbclid` não é mais cortado em 200 caracteres. Um referrer sem campanha não substitui mais a origem da sessão.
- O Pixel da Meta não dispara mais um `PageView` automático, sem `event_id`, a cada troca de página. Fica só o do site, com o mesmo ID no navegador e na Conversions API.
- Conta criada por Google ou Discord passa a contar como cadastro (`CompleteRegistration`, `sign_up` no Google), uma vez, na primeira página depois do retorno do provedor.

## [2.15.0] - 2026-12-30

### Adicionado

- Admin → Integrações → Analytics & Pixels: **vários contêineres do GTM** em lista, como já existia para GA4 e pixels. O contêiner de uma agência carrega junto com o do site, no mesmo `dataLayer`. **Testar conexão** valida cada ID.
- Cada evento da Meta vai ao `dataLayer` como `pdl_meta`, com nome, tipo, parâmetros e o mesmo `event_id` do pixel e da Conversions API, para tags de agência reaproveitarem (só com consentimento de marketing e GTM configurado).

### Alterado

- O site envia os eventos da Meta com `trackSingle` / `trackSingleCustom` só para os pixels cadastrados no painel. Um pixel instalado por fora (por exemplo pelo contêiner de uma agência) não recebe mais os eventos do site.

## [2.14.0] - 2026-12-30

### Adicionado

- Eventos de permanência para qualificar público na Meta (todos os pixels, navegador e Conversions API com o mesmo `event_id`) e no GA4/GTM: `Engaged30s`, `Engaged60s`, `Engaged120s`, `Engaged180s`, `QualifiedVisitor` (120 segundos ativos e duas páginas diferentes) e `ReturningVisitor` (sessão nova em outro dia). Só conta o tempo com a aba visível, a janela com foco e interação recente, soma entre as páginas, sai uma vez por sessão e respeita o consentimento de marketing.
- Auditoria da Conversions API: cada evento entregue guarda quantos eventos a Meta recebeu e o `fbtrace_id` da resposta, visíveis e pesquisáveis no admin. O log do backend registra pixel, IDs dos eventos e `fbtrace_id` de cada lote, sem token nem dados do jogador.

## [2.13.1] - 2026-12-30

### Corrigido

- Conversions API da Meta: o mesmo evento não é mais enviado duas ou três vezes pelo servidor. Com vários workers do gunicorn (ou o beat do Celery junto), um envio podia pegar eventos que outro envio ainda estava entregando. Agora cada lote fica reservado enquanto espera a resposta da Meta, e a reserva vence sozinha se o processo cair no meio.
- Admin → Integrações → Analytics & Pixels: com um pixel só, o token salvo na linha dele aparece como token do pixel, e não mais como "token para todos".

## [2.13.0] - 2026-12-22

### Adicionado

- Vários GA4 e vários pixels do TikTok ao mesmo tempo, como já existia para a Meta: cada evento vai para todas as propriedades e pixels da lista, para um pixel novo treinar com o volume de um já aquecido. **Testar conexão** valida cada ID do GA4.

### Alterado

- Admin → Integrações → Analytics & Pixels: GA4, pixels da Meta e pixels do TikTok são cadastrados em listas do painel, com botão de adicionar e remoção por linha, em vez de um campo com IDs separados por vírgula. A tela recusa ID inválido ou repetido.
- O token da Conversions API pode ser informado ao lado de cada pixel da Meta, em vez de uma lista com vírgulas na mesma ordem dos pixels. O campo antigo vira o token para todos os pixels. Configurações já salvas (um token para todos ou um por pixel) continuam valendo, e cada pixel mantém o seu token quando a lista é reordenada ou perde um pixel.

### Corrigido

- Dois pixels da Meta com o mesmo token na lista de tokens por pixel não desligam mais a Conversions API.
- A vitrine de apoiadores e afiliados da home segue o visual do tema: título com kicker, cartões e caixa de vazio iguais aos das outras seções e botões do site, em vez do cartão genérico do painel com textos empilhados.

## [2.12.0] - 2026-12-22

### Adicionado

- Opção de tema `pages.comingSoon.placement: "home"`: com o Coming Soon ligado, `/` abre a home clássica com a data e a contagem da abertura entre o slogan e os botões, no lugar da página de Coming Soon. A faixa some sozinha na hora marcada. Desligada por padrão; temas sem a opção não mudam.
- Opções de tema `pages.home` para a home clássica: botões do topo (internos ou `https`), cards de destaque, ordem e visibilidade das seções, abas do ranking, emblema e alinhamento do topo. Sem declarar nada, a home continua igual.
- Opções de tema em `pages.comingSoon`: `actions` troca ou esconde os botões da Coming Soon, `precision` define a menor unidade do relógio e `openBannerHours` mantém na home o aviso "O servidor está aberto!" por até 72 horas depois da abertura.
- Opções de tema em `pages.site` para o site clássico: esconder itens do menu e acrescentar até 4 links, faixa de aviso com link e data para sumir (o visitante pode fechar) e ícones das redes do painel no rodapé.

### Corrigido

- Pagamento aprovado pelo provedor depois de o jogador cancelar o pedido no painel passa a ser creditado uma única vez, em vez de ficar cobrado e sem moedas. Só vale para a cobrança que pertence ao pedido.
- Bônus de PIX e de primeira recarga da campanha agora chegam à carteira, com as mesmas regras do simulador da equipe. O meio de pagamento vem do provedor; a primeira recarga é decidida com o jogador bloqueado, então duas confirmações simultâneas concedem o adicional uma vez. Simulações (`mock`) não contam como recarga; pedidos estornados continuam contando.
- `restore --from-cloud` valida o backup baixado antes de movê-lo: um download corrompido não substitui mais a cópia local íntegra de mesmo nome.
- Atualizar pelo instalador (Linux e Windows) sem `--bind-address`/`--port` mantém o endereço e a porta do `.env`, em vez de voltar para `0.0.0.0:8080`. O instalador Linux também aceita diretório relativo (`--dir ./painel`).
- Troca de nome, troca de sexo e compra de slot desativadas pela equipe somem do painel e são recusadas antes do débito, em vez de cobrar o preço padrão.
- Admin → Servidor e Coming Soon enviam só os campos alterados: dois administradores salvando campos diferentes não se sobrescrevem. Um PUT parcial em `/staff/panel/` não apaga mais nome, descrição e crônica.
- A busca da wiki em inglês e espanhol procura no texto que o jogador vê (tradução, ou texto base quando não há tradução).
- Ranking de clãs desativado some da home (seção, contador e atalho) sem consultar a API. O contador de clãs mostra `50+` acima das posições publicadas e `—` em caso de falha, em vez de 10 ou 0.
- O envio de backup à nuvem com rclone via Docker monta também o `--output-dir` fora da pasta padrão.
- Deploy e atualização reaplicam os overlays registrados em `PDL_COMPOSE_OVERLAYS` (como o Ollama), em vez de removê-los como órfãos. `configure-production --denkynho-provider ollama` registra o overlay.
- A vitrine de recargas lê preços, faixas de bônus e campanha uma vez por requisição, sem crescer em consultas com o catálogo.
- Os temas de catálogo deixam de re-renderizar a home a cada segundo: o relógio do Warhorn atualiza só a si mesmo.
- A contagem da Coming Soon arredonda os segundos para cima e sincroniza ao voltar para a aba, sem pular nem atrasar o último segundo.

## [2.11.0] - 2026-12-20

### Adicionado

- Meta Conversions API: os eventos do Pixel também saem pelo servidor com o mesmo `event_id` (deduplicação), Advanced Matching em SHA-256 (e-mail, nome, país, ID do jogador) e cookies `_fbp`/`_fbc`. Compra aprovada (inclusive por webhook) e conta de jogo criada são enviadas pelo servidor. Fila com reenvio, auditoria no admin e comando `flush_meta_events`. Token e código de teste em Admin → Integrações → Analytics.
- Vários pixels da Meta ao mesmo tempo: `VITE_META_PIXEL_ID` e `META_CAPI_ACCESS_TOKEN` aceitam listas separadas por vírgula, e cada evento (navegador e servidor) vai para todos os pixels com o mesmo `event_id`. Serve para um pixel novo treinar com o volume de um pixel já aquecido.
- Novos eventos de conversão: download do client, login e voto (Meta, GA4/GTM e TikTok quando aplicável).
- Primeira e última origem do jogador (UTMs, `fbclid`, `gclid`, `ttclid`, referrer) salvas na conta, respeitando o consentimento de cookies.

### Alterado

- O gancho `payment.settled` passa a incluir `amount`, `currency` e `package_code`.

## [2.10.8] - 2026-12-20

### Corrigido

- O banco do jogo ligado em **Admin → Integrações → Lineage** passa a valer sem editar o `.env`. Antes, o backend escolhia a conexão no boot só pelo `.env` (`LINEAGE_DB_ENABLED=false`) e ficava no modo sem banco mesmo com o painel ligado, o que obrigava a gravar `LINEAGE_DB_ENABLED` e `LINEAGE_QUERY_MODULE` no `.env` e recriar os containers após cada atualização. Agora ligar, desligar ou trocar o módulo pelo painel recompõe a conexão na hora, no backend, no ASGI e no Celery, e os comandos `prepare_lineage_database` e `prepare_game_exchange` também leem o painel.

## [2.10.7] - 2026-12-20

### Corrigido

- A ficha do personagem respeita os módulos desligados no painel. Com **Inventário** desativado, o card de itens equipados, inventário e warehouse some e a API do inventário não é mais consultada, em vez de mostrar erros. Os atalhos (Inventário, Marketplace e Lojas do jogo) seguem cada um o seu módulo, e o card some quando todos estão desligados.
- O atendimento mostra "Equipe" + o nome do servidor configurado (PT, EN e ES) no lugar de "Equipe PDL", tanto no atendente quanto nas respostas da equipe. A API devolve `assigned_to: null` quando o chamado não tem responsável.

## [2.10.6] - 2026-12-10

### Corrigido

- Links de redefinição de senha, verificação de e-mail, retorno OAuth e vínculo de conta não chegam mais às métricas. Essas rotas não disparam `page_view` nem carregam tags; os tokens saem da barra de endereço antes de métricas e Sentry iniciarem; as demais páginas são medidas sem query string e sem identificadores de conta e personagem.
- Links de banners aceitam apenas caminhos internos (`/pagina`) ou `https://`, tanto ao salvar (painel staff e admin) quanto ao clicar. Destinos como `javascript:` ou `//host` são recusados.
- `?limit=` com texto no ranking e na busca de personagens responde 400 em vez de cair no padrão ou gerar 500; o ranking desconhecido não repete mais o valor recebido na mensagem de erro.
- O site Nginx gerado por `./setup.sh nginx --ssl` envia HSTS também no HTML e cada cabeçalho de segurança uma única vez (sem `X-Frame-Options` duplicado ou conflitante), com `no-referrer` nas páginas que recebem tokens. Instalações existentes aplicam rodando `./setup.sh nginx` de novo.
- O Nginx da SPA responde 404 para arquivos ocultos (`/.env`, `/.git/…`) e `.map`, em vez do `index.html`.

## [2.10.5] - 2026-12-10

### Corrigido

- O nome de catálogo de um item da loja agora pode ser editado no painel staff e aparece na vitrine, no carrinho e no checkout. Antes a loja sempre mostrava o nome do item do jogo pelo ID, mesmo com outro nome salvo. Deixar o nome em branco usa o nome do item; ícone e metadados continuam vindo do ID.

## [2.10.4] - 2026-12-06

### Corrigido

- `prepare_game_exchange` falhava com `1142 CREATE command denied` mesmo com `pdl_exchange_receipts` já criada pelo root, porque o MariaDB confere o privilégio `CREATE` antes do `IF NOT EXISTS`. Agora o comando confere a tabela antes e só tenta criá-la quando falta. Se o `CREATE` for negado, mostra o `CREATE TABLE` e o `GRANT` com a conta exata do painel para rodar como root. `prepare_lineage_database --with-exchange` segue a mesma regra.
- `prepare_lineage_database` dizia que as colunas de `accounts` estavam prontas quando o `ALTER` era negado. Agora para e lista os `ALTER TABLE accounts ADD COLUMN` que faltam, e o teste de integração do Lineage no admin deixa de marcar as colunas como prontas nesse caso.

## [2.10.3] - 2026-12-06

### Corrigido

- No dialeto Eternity (L2JEternity), o câmbio de moedas entre a carteira e o jogo ficava indisponível ("Este serviço não está disponível neste servidor.") e `prepare_game_exchange` falhava com `Query 'exchange_create_receipts' não existe no dialeto 'eternity'`. O dialeto ganhou as consultas de câmbio: o envio entra na fila `webshop_deliveries` e o retorno consome as moedas sem encantamento do inventário e do armazém.
- A verificação de prontidão do câmbio passa a usar a fila de entrega de cada dialeto e a listar as tabelas que faltam ou não estão em InnoDB. `prepare_game_exchange` mostra essa lista.
- Bots que acessam a máquina pelo IP (IPv4 ou IPv6) em vez do domínio deixam de encher o log do backend com `DisallowedHost` e traceback. O site do Nginx gerado por `./setup.sh nginx --ssl` ganhou um `:443` padrão que recusa o handshake de qualquer nome que não seja o domínio; antes só o `:80` tinha esse bloqueio, e o HTTPS pelo IP chegava ao Django. O backend também descarta o log `django.security.DisallowedHost` e o Sentry ignora esse evento. Instalações existentes aplicam o novo site rodando `./setup.sh nginx` de novo depois do update.

## [2.10.2] - 2026-12-06

### Corrigido

- Atrás do Cloudflare com um proxy no host (Cloudflare → proxy do host → Nginx do painel), o painel lia o IP da borda do Cloudflare em vez do IP do jogador. Os topsites que conferem o voto por IP (Hopzone, Topzone e outros) respondiam "não votou", mesmo com o voto contado. Agora `extract_client_ip` pula os saltos de rede interna/Docker e da borda do Cloudflare e, se só sobrar a borda, usa o `CF-Connecting-IP`. Isso vale também para a auditoria, o consentimento LGPD e os limites por IP. Faixas de outros CDNs ou balanceadores podem ser listadas em `TRUSTED_PROXY_CIDRS`.

### Adicionado

- Quando o topsite não confirma o voto, o jogador vê o IP que foi conferido. O log do backend registra o evento `vote.check_refused` com o IP, o status HTTP e a resposta do topsite, com a chave mascarada.

## [2.10.1] - 2026-12-05

### Removido

- Hopzone.eu, iTopZ e L2 TopGameServer saíram do catálogo de votos: o primeiro está fora do ar, o segundo redireciona a lista para fora do site e o terceiro bloqueia o acesso. Topsites já cadastrados com eles ficam inativos e passam para Personalizado.

### Corrigido

- O link de voto padrão do Hopzone.net aponta para o endereço atual (`/site/vote/<ID>/1`); o antigo dava 404. O ID aceita `107905`, `107905/1` ou o link inteiro.
- Links de voto padrão atualizados também no L2Votes (`/vote/<ID>`), HotServers (`/l2-servers/server-<ID>/vote`) e L2RankZone (`/lineage2-servers/server/<ID>/vote`), que davam 404.
- Top 4TeamBR passa a conferir pela API atual (`api.php`, chave em `Authorization: Bearer`); a URL antiga devolvia a página de voto e nunca confirmava.
- Erro em `response_error` (HotServers) também conta como conferência indisponível.
- O configurador de votos recusa URL de conferência sem `{ip}` ou `{player_id}`, como o endpoint de total `/lineage2/votes` do Hopzone, que nunca confirmaria o voto de um jogador.
- Quando a API do topsite responde com erro (chave inválida, por exemplo), o jogador vê "conferência indisponível" em vez de "voto não confirmado".
- Depois de um update, o navegador e o CDN deixam de servir o CSS antigo do painel. As folhas embutidas em `/theme/` levam um carimbo do build, e telas novas como a de votos não aparecem mais sem estilo.
- O certificado TLS do MySQL do Lineage continua funcionando depois de atualizar pelo instalador. O `docker-compose.prod.yml` passa a montar `secrets/lineage-mysql` sempre nos serviços `backend`, `asgi` e `celery_worker`, então a edição manual que o update apagava deixa de ser necessária. O pacote da release já traz a pasta, e o update preserva o `ca.pem`.
- Com `LINEAGE_DB_SSL=true` e o PEM ausente, o vínculo de conta e as demais consultas ao jogo respondem `503` com o código `LINEAGE_SSL_FILE_MISSING` em vez de um erro 500 genérico. O log do backend indica o caminho que faltou. Guia em [TLS no MySQL do Lineage 2](../integracoes/lineage-mysql-ssl.md).

## [2.10.0] - 2026-12-05

### Adicionado

- Sistema de votos (vote reward) em `/panel/vote`: o jogador vota nos topsites, e o painel confere o voto na API do topsite antes de entregar a recompensa na bag ou direto no personagem. A página mostra o contador de cada topsite, o combo por votar em todos, o ranking mensal e o histórico. Há trava por conta e por IP, com limite de tentativas.
- Configurador em `/panel/admin/vote` com catálogo de topsites (L2JBrasil pelo `player_id` oficial, L2Topzone, Hopzone, iTopZ, L2Votes, L2Top.co, HotServers, L2RankZone, TopGameServer, L2Network, 4TeamBR e personalizado). Inclui recompensas com chance, chave de API cifrada, URLs e padrão de sucesso editáveis, teste da API e auditoria dos resgates. Guia em [Sistema de votos](../funcionalidades/votos.md).

## [2.9.3] - 2026-12-04

### Adicionado

- Itens da loja podem ser vendidos exclusivamente em pacotes, com a venda avulsa desligada.

- A loja aceita ofertas com enchant e augment nos módulos compatíveis, além dos seis atributos elementais no Eternity High Five. O administrador pode conferir uma prévia e enviar imagens próprias para itens e pacotes. O jogador vê os atributos com símbolos no catálogo, no carrinho, no recibo e na bag.

- No Eternity, o painel preserva o augment e os atributos elementais dos itens: a ficha os mostra, a retirada e a transferência os mantêm, e a entrega os envia pela fila `webshop_deliveries`. Itens com modificadores diferentes ficam em pilhas separadas.

### Alterado

- A vitrine e o carrinho da Loja têm um layout adaptável. Ofertas únicas ocupam a largura disponível e o total fica junto à ação de finalizar a compra.

### Corrigido

- A retirada do Eternity não perde mais o augment e os atributos do item; a retirada de um item simples nunca leva um exemplar com modificadores.

## [2.9.2] - 2026-12-01

### Adicionado

- O Eternity entrega itens do painel, inclusive encantados. Personagens online recebem pela fila `webshop_deliveries` do gameserver, com `LINEAGE_ALLOW_ONLINE_DELIVERY`; offline, direto no inventário, quando há intervalo de IDs reservado.

### Corrigido

- O alocador de IDs do Eternity não reaproveita IDs que ainda têm atributos gravados no jogo.
- O log de requisições com erro inclui o código, a mensagem pública e os nomes dos campos inválidos.

## [2.9.1] - 2026-11-21

### Adicionado

- O catálogo Eternity declara High Five e oferece retratos e classes iniciais Kamael. A criação pelo painel usa um intervalo de IDs de objeto reservado no gameserver.
- O catálogo Eternity inclui os metadados de 42.213 itens e 21.297 skills do seu datapack, com nomes, tipos, níveis, encantos e as imagens disponíveis. Os demais módulos continuam usando os catálogos padrão.

### Corrigido

- A ficha do personagem e as fichas de comércio separam as skills da classe base e de cada subclasse, preservando as abas Ativas e Passivas. No Eternity, o seletor mostra o nome de cada classe.
- Os pacotes incluem ícones do Eternity com IDs compartilhados e variantes de textura. A ficha tem imagem para todas as skills encontradas no backup de homologação.

## [2.9.0] - 2026-11-21

### Adicionado

- Catálogo `eternity` para contas, personagens, inventário, rankings e informações do mundo no schema Eternity.

## [2.8.4] - 2026-11-14

### Adicionado

- Os pacotes de tema podem traduzir a navegação, o hero e os demais textos públicos pelo seletor de idioma.

### Corrigido

- O cabeçalho do catálogo exibe o botão de conta antes do seletor de idioma.
- Informações no Warhorn usa o vídeo do tema, botões compartilhados e navegação de seções ajustada para telas de menor altura.

## [2.8.3] - 2026-11-14

Correções de identidade pública e carregamento de temas. A API acompanha a versão 2.8.3; esta atualização não exige migração de banco.

### Adicionado

- Os 20 layouts públicos reproduzem vídeo na área de abertura, incluindo o PDL Classic e os aliases legados, preservando a composição escolhida. O vídeo do pacote tem prioridade sobre o fallback interno; a troca pelo painel atualiza o player. A reprodução compartilha loop sem áudio, variante móvel e poster em caso de falha, sem imagens internas encobrindo Warhorn e Twinwake; pacotes podem ajustar altura e enquadramento por tokens CSS.

### Corrigido

- O carregamento aguarda o tema ativo e seu CSS, mantém o loading em falhas com nova tentativa e evita mostrar o Classic como fallback. O splash inicial começa sem marcas da plataforma e a atualização preserva o tema anterior até a substituição estar pronta.
- O HTML inicial e o `robots.txt` usam a identidade pública do projeto, inclusive em temas sem arquivo de metadados. O fallback HTML indisponível fica neutro e com `noindex` provisório, evitando publicar título e descrição padrão da plataforma.
- Menus móveis deixam de repetir destinos como Download e Criar conta, fecham por Escape e seleção de rota, contêm o foco e restauram a rolagem. A navegação lateral do Ironspine não sobrepõe o menu; cabeçalhos compactam a navegação em telas menores.
- O Gemwright aplica a estrutura do portal e os limites de tamanho do logo também a temas instalados, evitando cabeçalho desproporcional e controles sem estilo.

## [2.8.2] - 2026-11-03

Lançamento de segurança com as correções da auditoria de compras, pagamentos e entrega de itens (LBN-01 a LBN-07) e da vistoria seguinte (VST-01 a VST-07). Inclui a migração `payment.0004`, que acrescenta tentativas de cobrança, histórico de estornos e campos de revisão financeira aos pedidos; aplique-a antes de reiniciar os workers. Também traz novas opções da carteira para a equipe. A API acompanha a versão 2.8.2.

### Adicionado

- A equipe pode desligar, em **Admin → Integrações → Pagamentos → Recursos da carteira**, a compra com valor personalizado, a transferência entre jogadores e a opção **Trazer moedas do jogo**. O valor personalizado também aceita mínimo e máximo em moedas do site. Desligado, o bloco some da carteira e a API recusa a operação; câmbios pendentes ainda podem ser retomados.
- IDs de item ficam visíveis só para a equipe: o jogador vê o nome da moeda e dos itens no câmbio, no inventário, nos leilões e na ficha do personagem, e a API do câmbio não envia mais o ID do item ao jogador.
- Estornos, reembolsos parciais, chargebacks e disputas do Mercado Pago e do Stripe agora conciliam a carteira automaticamente, uma única vez por evento: moedas e bônus saem na proporção do valor devolvido, o saldo já gasto fica registrado como devedor e o pedido vai para **Revisão manual**; disputa aberta só marca revisão, disputa perdida vira chargeback. O admin do pedido mostra tentativas e estornos. Veja [Estornos e disputas](../integracoes/pagamentos.md#estornos-e-disputas).
- A retirada de itens do jogo tem campo **Encantamento**; selecionar um item na lista preenche o valor.

### Corrigido

- Personagem comprado no marketplace ou arrematado em leilão ia para a conta de jogo com o mesmo login do nome de usuário do painel, mesmo quando essa conta era de outra pessoa. Agora o comprador escolhe uma das contas vinculadas a ele; o leilão confere o vínculo de novo no fechamento e, se ele caiu, devolve o lance e o personagem ao vendedor. Lances de leilão de personagem nunca ficam presos quando a entrega não acontece.
- O envio de itens ao jogo e o lance em leilão de item só aceitam personagem da conta informada.
- A retirada de itens trava o personagem como offline e da conta dentro da transação do jogo, evitando que o servidor devolva itens retirados de um personagem que entrou no jogo no meio da operação.
- Duas compras simultâneas da mesma caixa não cobram mais duas vezes.
- O vínculo de conta por e-mail não revela mais quais e-mails têm conta no jogo, tem limite de pedidos (`THROTTLE_LINK_EMAIL`, padrão 5/hora) e o link só vale para quem o pediu.
- O repasse de comissão de apoiador fica bloqueado enquanto algum comprador ligado a ele tem estorno ou disputa em revisão.
- Duas transferências simultâneas da bolsa para o inventário podiam entregar os mesmos itens duas vezes. A bolsa agora é bloqueada antes da leitura em todos os fluxos que adicionam, consomem ou transferem itens.
- Retiradas e envios simultâneos entre o painel e o jogo podiam entregar duas vezes a mesma unidade. O consumo agora é condicional nos dois bancos, toda a retirada roda em uma transação do jogo, e a entrega ao jogo é o último passo do envio.
- A retirada do jogo juntava exemplares com encantamentos diferentes e creditava o lote inteiro com o encantamento do último (um +0 e um +20 viravam dois +20). Cada retirada agora consome só o encantamento escolhido, nos três dialetos.
- Retomar um câmbio pendente depois de perder o vínculo da conta ainda movimentava moedas. A retomada agora revalida o vínculo: uma operação não aplicada no jogo é encerrada (com estorno do envio) e uma já aplicada continua sendo conciliada.
- Uma nova tentativa aprovada depois de um pagamento recusado respondia erro e não creditava. Cada tentativa tem agora chave de idempotência própria, reutilizada em reenvios e timeouts; uma cobrança pendente é conferida no provedor antes de criar outra, e aprovações tardias de tentativas anteriores são creditadas uma vez.

## [2.8.1] - 2026-11-01

Correção da tela de câmbio, que ainda mostrava fração de moeda em **Saldo a debitar**. Sem migração. A API acompanha a versão 2.8.1.

### Corrigido

- A tela de câmbio ainda mostrava fração em **Saldo a debitar** (`0,01` com taxa 100): agora começa em uma moeda inteira, só aceita múltiplos da taxa, avisa quando a quantidade não fecha e mostra a taxa de retirada sem casas sobrando.
- Os detalhes do pedido mostram bônus aplicado e total creditado sem casas decimais.

## [2.8.0] - 2026-11-01

Lançamento que separa moedas do site de dinheiro real e corrige o câmbio com o jogo, que multiplicava o envio pela taxa de compra. A API acompanha a versão 2.8.0.

Antes de atualizar, faça backup: a migração arredonda saldos e não pode ser revertida. Depois, revise **Conversão para o jogo** em Admin → Moedas, que começa com o valor usado até agora.

### Alterado

- Moedas do site agora são sempre números inteiros, separadas de dinheiro real: saldo, preços, lances e comissões aparecem como `2.500`, e APIs e formulários recusam frações. A atualização arredonda saldos para baixo com registro no extrato, sobe preços fracionados para o inteiro seguinte e preserva o histórico. Veja [Moedas inteiras](../funcionalidades/economia-jogador.md#moedas-inteiras).

### Corrigido

- Câmbio com o jogo: a taxa de compra (coins por 1 BRL) também definia quantas unidades o personagem recebia, e `1 BRL = 100 moedas` transformava 2.500 de saldo em 250.000 no jogo. A nova **Conversão para o jogo** em Admin → Moedas é independente. A atualização preserva a taxa em uso; revise o valor e leia [o aviso sobre reduzir a taxa](../integracoes/cambio-painel-jogo.md#taxa-de-conversão-com-o-jogo).
- O campo de quantidade do câmbio não mantém mais um zero à esquerda depois de ser limpo.

## [2.7.7] - 2026-10-28

Lançamento com estilos opcionais de página nos pacotes de tema: guia por categorias na `/info`, galeria de memórias na Coming Soon e limites de encantamento por tipo de equipamento. A API acompanha a versão 2.7.7.

### Adicionado

- Estilos de página opcionais nos pacotes de tema (`pages` no `theme.json`): a `/info` pode usar o guia por categorias, com faixa de rates, uma categoria por vez e detalhes expansíveis, e a Coming Soon pode usar a galeria de memórias, com data em destaque, countdown e troca automática de cenas. Estrutura e imagens vêm do tema, textos do locale do pacote em pt/en/es e números da configuração do servidor. Temas sem o bloco mantêm as páginas clássicas, e links antigos da `/info` com `#hash` continuam funcionando.
- Coming Soon com fundo fixo opcional e trilha `.mp3` do tema, iniciada pelo clique no banner da página, com botão para ligar e desligar o som.
- A Coming Soon pode trocar as cenas sozinha mesmo com movimento reduzido (`pages.comingSoon.autoplay`: `always`). O padrão `respect-motion` continua respeitando essa preferência e pausando no ponteiro ou no foco.
- Limites de encantamento opcionais por tipo de equipamento (`weapon`, `armor`, `jewel`) no `metadados.json` do tema.

## [2.7.6] - 2026-10-20

Lançamento com o nome do projeto nos e-mails, entrada pelo login social na conta já existente e ocultação dos cartões de personagem quando a ação está desligada. A API acompanha a versão 2.7.6.

### Corrigido

- Login com Google ou Discord entra na conta já cadastrada com o mesmo e-mail, em vez de tentar criar outro cadastro. A confirmação pendente do e-mail local é concluída pelo provedor.
- Desativar alteração de nickname, sexo ou destravar no personagem remove o cartão inteiro do painel.
- E-mails de verificação, redefinição de senha, vínculo de conta e teste SMTP usam o nome público do projeto (Painel e servidor, tema ativo ou `PROJECT_TITLE`) em vez de “PDL PRO” fixo.

## [2.7.5] - 2026-10-13

Lançamento com exclusão administrativa de cadastros e controles independentes para exibição de jogadores online e status do servidor. A API acompanha a versão 2.7.5.

### Adicionado

- Exclusão com confirmação no painel para notícias, produtos/pacotes da loja, cupons, configurações e conteúdo dos jogos e metadados de itens customizados. Verificação de vínculos preserva carrinhos, composição de pacotes, progresso e históricos; compras mantêm suas fotografias de itens.
- Controles independentes de jogadores online e status do servidor em Administração → Recursos → Conteúdo, aplicados ao site, painel e templates de tema, com preservação das demais estatísticas.

## [2.7.4] - 2026-10-12

Lançamento com bosses épicos e normais configuráveis, integração com o acervo de NPCs e candidaturas de afiliados acessíveis pela landing. O administrador controla a exibição pública dos apoiadores e o recebimento de candidaturas. A API acompanha a versão 2.7.4.

### Adicionado

- Vitrine de apoiadores e afiliados aprovados na landing, com solicitação de parceria e controles administrativos independentes para exibição pública e candidaturas.

- Catálogo administrativo de bosses épicos e normais, incluindo NPCs customizados, com nome, categoria, origem do respawn e ativação; nova aba de raids no ranking público.
- Integração com o acervo XML de NPCs para nomes e níveis no ranking e preenchimento de nomes no cadastro administrativo.

### Corrigido

- Área pública de apoiadores respeita a desativação do programa; novos candidatos preservam o destino do formulário ao passar por login e cadastro.

- Boss sem registro de respawn exibe informação indisponível em vez de ser apresentado como vivo.

## [2.7.3] - 2026-10-09

Lançamento com checkout integrado ou por redirecionamento na Stripe e no Mercado Pago, nomes configuráveis da moeda virtual e da carteira, nome na fatura do Mercado Pago e destino personalizado de destravamento de personagens, além de correções de exibição de moedas e coordenadas negativas. A API acompanha a versão 2.7.3.

### Adicionado

- Destino personalizado de destravamento de personagens no admin, com coordenadas X/Y/Z negativas e opção de restaurar o padrão do servidor.

- Checkout configurável por provedor: formulário integrado ou redirecionamento para Stripe/Mercado Pago, com aviso de responsabilidade, retorno à carteira e confirmação segura do saldo.

- Nome da moeda virtual configurável por instalação, compartilhado em saldos, preços, recargas, compras internas e relatórios, com fallback de idioma e suporte nas descrições de novas cobranças.

- Nome visual do banco/carteira editável por instalação, com fallback para o título do tema e limite de 80 caracteres.
- Nome na fatura do cartão do Mercado Pago editável por instalação no painel de integrações, separado da descrição da cobrança, com limite de 13 caracteres e traduções PT/EN/ES.

### Corrigido

- Coordenadas iniciais de personagens aceitam digitação direta de números negativos nos eixos X/Y/Z, sem recorrer às setas; entradas incompletas e fora do limite bloqueiam o envio.

- Preços de marketplace, leilões, serviços, baús e fichas exibem moedas da carteira; bônus diário e ajuda dos jogos deixam de indicar reais. Recargas mantêm a moeda real da cobrança. Traduções PT/EN/ES e valores de débito preservados; modal de fichas mantém pacotes e confirmação acessíveis no celular.

## [2.7.2] - 2026-10-09

Lançamento com criação de personagens configurável (atributos iniciais e kits de itens por classe), novos retratos por classe e sexo e descrições personalizáveis das cobranças Stripe e Mercado Pago. A API acompanha a versão 2.7.2.

### Adicionado

- **Retratos por classe e sexo**: oito imagens de magos/xamãs complementam os dez retratos existentes, e uma ilustração das cinco raças identifica o Padrão geral. Criação e personagens atuais distinguem as linhagens físicas e mágicas, incluindo terceiras classes. O admin permite alternar masculino/feminino na prévia sem alterar o perfil salvo.

- **Criação de personagens**: atributos iniciais e kits de itens/equipamentos configuráveis no admin, com padrão geral e perfis por classe. Level, XP/SP, título e posição são aplicados com os itens em uma transação no banco do jogo. Atalho próprio no módulo Servidor abre diretamente a configuração, com editor visual, resumo em tempo real e animações que respeitam movimento reduzido.

- Descrições das novas cobranças Stripe e Mercado Pago editáveis separadamente no painel de integrações, com fallback para o texto padrão, exibido como placeholder nos campos vazios. Ajuda pelo botão “?”, com visual próprio e cores do tema, explica as variáveis de quantidade e pacote, substituídas nas cobranças dos dois provedores.

## [2.7.1] - 2026-10-05

Lançamento com envio de moedas e itens para personagens online, novos papéis e gestão de acessos, representação de contas de jogadores e correções de consentimento de rastreamento e logs no Windows. A API acompanha a versão 2.7.1.

### Adicionado

- **Envio de moedas e itens online**: configuração em Admin → Integrações → Lineage permite enviar ao personagem conectado pela fila `items_delayed`, quando o game server a processa online. A retirada continua exigindo personagem offline; recibos preservam a repetição segura do câmbio.

- **Papéis e menor privilégio**: Divulgador, Parceiro, Suporte e Editor; papéis combináveis por grupos, capacidades por operação nas APIs e navegação da SPA. O Django Admin/Jazzmin separa entrada de permissões, impede autopromoção e edição delegada de grupos, restringe consultas pessoais e reserva escrita direta não editorial ao superadministrador. Gerenciamento de papéis na lista de usuários da SPA, com prévia de capacidades, auditoria e proteção contra alterações concorrentes. Cargos identificados por etiquetas coloridas e ícones, opções de delegação em cartões e prévia visual das capacidades, respeitando o tema ativo. A prévia explica cada cargo pessoal selecionado, mesmo quando não concede acesso administrativo. Guia de concessão, revogação e migração dos acessos anteriores.

- **Acesso como usuário**: listagem e busca de usuários do site no admin do painel; superadministradores podem acessar contas de jogadores com as permissões da conta e voltar à identidade original por um botão fixo. A troca fica registrada, impede acesso a contas de equipe e revoga as sessões de representação ao encerrar.

### Corrigido

- **Rotação dos logs no Windows**: gravação coordenada entre processos evita o `WinError 32` ao renomear `app.log`, mantendo a rotação e os registros com o autoreload e workers.

- **Consentimento de rastreamento**: comandos Google usam o protocolo esperado pelo GTM, com estado inicial definido antes da API. A revogação e a redefinição também valem entre abas; bibliotecas opcionais gerenciadas pelo PDL aguardam autorização e o carregamento tardio não duplica a primeira visualização. Tags Meta externas exigem configuração correspondente no GTM.

## [2.7.0] - 2026-10-03

Lançamento com micro-recursos, reorganização do controle de disponibilidade, correções de Analytics, prévias de links e restauração de backups. A API acompanha a versão 2.7.0.

### Adicionado

- **Micro-recursos**: 78 controles dentro das seis categorias, com subcategorias recursivas para comércio, carteira, inventário, jogos, recompensas, contas e personagens, perfil, apoiadores, notificações, suporte, ajuda e conteúdo público. As telas e APIs respeitam cada ação e seus ancestrais, preservando preferências; o passe suspende resgates automáticos quando desativados. Catálogo e controles disponíveis em português, inglês e espanhol.

### Alterado

- **Controle de recursos**: resumo de disponibilidade efetiva, categorias com cores do tema e barras de atividade, cartões compactos e interruptores com transições. Estados têm indicação textual e animações respeitam movimento reduzido.

### Corrigido

- **Versão da API publicada**: a imagem do backend recebe a versão durante o build e a expõe nos endpoints de saúde, sistema e documentação OpenAPI.

- **Restauração com chaves antigas**: cada candidata precisa produzir um dump ou pacote de formato válido antes de ser aceita. Isso elimina a falha intermitente em que uma chave errada passava no padding AES-CBC e impedia a tentativa da chave correta de fallback.

- **Analytics sem instalação duplicada**: o painel prevalece sobre o `.env`, inclusive IDs vazios. A SPA aguarda a configuração pública; GTM assume as tags Google e os eventos seguem um único transporte, evitando instalação direta simultânea de GA4/Ads.

- **Prévias de links**: o HTML inicial em produção recebe os metadados SEO e Open Graph da configuração pública (ambiente, tema e admin), permitindo compartilhar a identidade do servidor sem depender da execução do React. A indisponibilidade da API preserva o fallback e o carregamento da SPA.

## [2.6.9] - 2026-10-02

Lançamento da versão 2.6.9 do PDL PRO com a Wiki da extensão Valorem, correções no checkout da carteira e atualização de segurança da autenticação JWT.

### Adicionado

- **Wiki Valorem**: extensão opcional com páginas de classes, comandos, itens, skills, NPCs, quests, locais, raid bosses e mapa, Seven Signs, stamina, bônus de enchant e calculadora de craft, com conteúdo em português, inglês e espanhol.
- **Substituição da Wiki por extensão**: o catálogo de extensões permite que o cliente forneça sua própria Wiki na rota existente, com descoberta automática e endpoint de status da extensão Valorem.

### Corrigido

- **Autenticação JWT**: atualização do PyJWT para 2.15.0 corrige GHSA-8wjv-2p76-3863 (CVE-2026-102265). Cabeçalhos JSON profundamente aninhados são rejeitados como token inválido nos fluxos HTTP e WebSocket, com testes de regressão.
- **Carteira / Stripe**: a reabertura após recusa de moeda mantém a Stripe ao trocar USD por BRL, inclusive com Mercado Pago fixo para compras novas, quando BRL está configurado na Stripe. A compra original é recotada sem alterar a quantidade de moedas.
- **Carteira / Mercado Pago**: o contêiner do formulário permanece renderizável após informar CPF/CNPJ, permitindo que o SDK calcule dimensões durante o carregamento.

## [2.6.8] - 2026-10-01

Lançamento da versão 2.6.8 do PDL PRO com suporte a moedas dinâmicas de cobrança na carteira, preços de pacotes configuráveis por moeda, resolução inteligente da moeda inicial pelo país da conta, gestão completa com tela dedicada em `/panel/admin/charge-currencies` e apresentações no Stripe.

### Adicionado

- **Tela dedicada de Moedas de Cobrança (`/panel/admin/charge-currencies`)**: interface administrativa completa com foco em alta experiência do usuário (UX) e design Dark Fantasy RPG, conjunto exclusivo de ilustrações esmaltadas (Enamel SVGs no padrão conquistas do PDL PRO), simulador de cotação em tempo real bidirecional com chips de valores rápidos, preenchimento com 1 clique (presets de moedas internacionais e latinas), prévia dinâmica do card de moeda, filtros rápidos por status e busca de moedas.
- **Moedas de cobrança dinâmicas**: tabela `wallet_charge_currency` e catálogo dinâmico de moedas (`WalletChargeCurrency`), permitindo habilitar e cotar qualquer moeda ISO 4217 com taxa própria de conversão para coins (`coins_per_unit`), mantendo compatibilidade de espelho com BRL e USD legados.
- **Preços de pacotes por moeda**: suporte a preços independentes por moeda em cada pacote de recarga (`CoinPackagePrice`), com edição dinâmica no painel administrativo (`/panel/admin/coin-packages`) e filtragem inteligente na carteira do jogador para pacotes com preço disponível na moeda ativa.
- **Gestão de moedas e Stripe Presentment no Admin**: seção "Moedas de Cobrança da Loja" em `/panel/admin/integrations` com listagem, adição, ajuste de taxa (`coins_per_unit`) e ativação/desativação, além da configuração de `STRIPE_PRESENTMENT_CURRENCIES` para limitar moedas ofertadas no Stripe. Proteção contra desativação ou exclusão da moeda de liquidação.
- **Django Admin (`/admin/`)**: modelos `WalletChargeCurrency` e edição tabular em linha de `CoinPackagePrice` registrados no Django Admin com busca e filtros operacionais.
- **Resolução inteligente de moeda inicial**: hierarquia na carteira (`localStorage` > país da conta do jogador `user.country` > moeda de liquidação da loja).
- **Tratamento de recusa Stripe multimoeda**: reabertura automática de pedido com fallback inteligente para a moeda de liquidação em cartões nacionais (BR) e moeda alternativa em cartões estrangeiros quando houver código de recusa `currency_not_supported`.
- **País na conta do usuário**: campo `country` (ISO 3166-1 alpha-2) integrado à entidade, repositório, perfil e serializadores de usuário.
- **Internacionalização completa**: strings de interface e mensagens de domínio traduzidas em português, inglês e espanhol (`.po`/`.mo` e JSONs).
- **Filtragem de rotas por recursos de sistema (`isNavigationItemEnabled`)**: utilitário compartilhado em `frontend/src/lib/navigation.ts` para verificar se destinos públicos (como `/wiki`, `/news`, `/rankings`, `/downloads`, `/roadmap`, `/faq`, `/stores`) estão liberados pelas chaves de `SystemResource`, ocultando links inativos de forma consistente nos shells de temas e layouts públicos.

### Alterado

- **Cotação de carteira (`CoinPricingService`)**: cotação de pacotes e valores avulsos baseada no repositório de moedas ativas e preços cadastrados, sem dependência estática de settings Django.
- **Content-Security-Policy (CSP) para Cloudflare Insights / RUM**: inclusão de `https://static.cloudflareinsights.com` na diretiva `script-src` no Nginx (desenvolvimento e produção) e nos cabeçalhos Django em `_CSP_SCRIPT_HOSTS`, liberando a telemetria do Cloudflare Web Analytics sem bloqueios no console.
- **Catálogo de pagamento**: `/api/v1/customer/payments/catalog/` expõe a interseção entre moedas habilitadas na loja e suportadas pelos gateways ativos (`currencies` e `packages[].prices`).
- **Modal de checkout**: aviso genérico no Stripe sobre reabertura em moeda alternativa sem fixar termos apenas para real/dólar.
- **Serializadores de pagamento dinâmicos**: serializadores `CreatePaymentOrderSerializer` e `PreviewBonusSerializer` atualizados para aceitar qualquer código de moeda dinâmico cadastrado no sistema, delegando a validação das moedas suportadas à camada de domínio e ao repositório `WalletChargeCurrency`.
- **Stripe Elements e carteiras digitais**: configuração padrão `{ wallets: { googlePay: 'never', applePay: 'never' } }` em `confirmStripePayment` para checkout de cartão, impedindo requisições ao manifesto do Google Pay que falhavam no console do navegador.
- **Consulta da Wiki e notícias na Página Inicial**: consultas da home vinculadas à presença dos dados de `resources`, evitando disparos antecipados ou chamadas quando o recurso estiver desligado na administração, e ocultando visualmente a seção da Wiki desativada.
- **Política de retentativas HTTP (`queryClient.ts`)**: bloqueio de repetições automáticas para códigos de erro de cliente `401`, `403` e `404`, prevenindo requisições redundantes a rotas protegidas ou desativadas.
- **Navegação em temas ([ClubTheme.tsx](file:///d:/PROJETOS/PDL/PRO/frontend/src/components/themes/ClubTheme.tsx), [PortalTheme.tsx](file:///d:/PROJETOS/PDL/PRO/frontend/src/components/themes/PortalTheme.tsx), [TemplateShell.tsx](file:///d:/PROJETOS/PDL/PRO/frontend/src/theme/templates/TemplateShell.tsx))**: links de navegação dos temas filtrados dinamicamente de acordo com os recursos ativos do sistema.

### Corrigido

- **Erro 400 ao reabrir pedido em moeda alternativa no Stripe**: correção do erro de validação em `/api/v1/customer/payments/` ao alternar automaticamente para moedas além de BRL/USD (ex.: EUR), e restrição para que a troca automática considere apenas as moedas aceitas pelo gateway Stripe.
- **Bloqueio de cliques múltiplos no checkout Stripe**: adição de trava de concorrência (`busy`) em `payStripe` para evitar disparos repetidos de confirmação ao clicar no botão durante o processamento.
- **Erro 403 e retentativas na Wiki pública**: eliminação das chamadas redundantes a `/api/v1/public/wiki/` na home quando o recurso estiver desativado no painel administrativo.
- **Erro 403 em Notificações e Web Push com recurso desativado**: adiamento da montagem do `NotificationCenter` e das chamadas ativas a `/api/v1/customer/notifications/` e `/api/v1/customer/push/vapid/` no `PrivateLayout` até a resolução completa dos recursos do sistema (`resources`), respeitando a trava de desativação (`ResourceGateMiddleware`) e impedindo requisições prematuras quando o módulo estiver desligado na administração.
- **Proteção de consultas ativas no Painel e Temas**: inclusão de guardas de presença de recursos (`Boolean(resources.data)`) em chamadas de tickets de suporte, mascote Denkynho, dados do dashboard do jogador e notícias em `PortalTheme` e `ClubTheme`, prevenindo erros 403 e requisições concorrentes durante o carregamento inicial.
- **Fallback automático para BRL na recusa de moeda estrangeira no Stripe**: aprimoramento de `isStripeCurrencyDecline` e `resolveStripeCardCountry` em `payments.ts` para detectar recusas de emissor por mensagens localizadas ("Seu cartão não aceita essa moeda."), `decline_code` e erros aninhados do PaymentIntent, garantindo que compras com cartão nacional em moeda estrangeira sejam reabertas e convertidas automaticamente em BRL no gateway ativo (Mercado Pago ou Stripe), notificando o jogador sem travar o checkout.
- **Erros de CORS e aviso `entityType` no checkout Mercado Pago**: ativação de `trackingDisabled: true` no SDK v2 para suprimir requisições de telemetria para `api.mercadolibre.com/tracks` (que resultavam em falha de preflight e `ERR_FAILED 499` no navegador), e definição dinâmica de `entityType: 'individual' | 'association'` para CPF e CNPJ tanto na montagem do Brick quanto no gateway backend, eliminando alertas de validação do pagador.

## [2.6.7] - 2026-09-30

Lançamento da versão 2.6.7 do PDL PRO com a escolha do método de recarga em BRL, as opções do checkout Mercado Pago, a recarga em reais pelo Stripe e o gerenciamento da conta do jogo.

### Adicionado

- **Opções do checkout Mercado Pago**: em Integrações → Pagamentos, o admin liga ou desliga PIX, boleto, cartão de crédito e cartão de débito. O checkout só oferece o que estiver ativo, e a carteira explica o fluxo quando resta só PIX ou só boleto.
- **Recarga em BRL pelo Stripe**: com o Mercado Pago inativo, a carteira cobra em reais pelo Stripe. Com os dois ativos, o jogador vê um seletor, Mercado Pago por padrão e Stripe como cartão.
- **Método fixo em BRL**: no mesmo cartão de política, quando Mercado Pago e Stripe estão ativos ao mesmo tempo, o admin escolhe se o jogador seleciona o método ou se um fica fixo. Mercado Pago fixo reserva o Stripe para USD; Stripe fixo tira o Mercado Pago da carteira. A criação do pedido recusa o método que ficou de fora.
- **Gerenciar conta do jogo**: em Contas, o jogador altera a senha do jogo, define a conta ativa e desvincula uma conta adicional sem apagá-la no servidor.

### Alterado

- **Carteira**: a troca de moeda só mostra BRL ou USD quando existe um método que a aceita. Os avisos separam o Stripe em dólar e em real. O seletor de Mercado Pago e Stripe usa a mesma faixa da troca de moeda.
- **Produção**: o boot de produção mantém o pagamento simulado desligado. O Nginx aumenta os buffers do proxy e envia `X-Frame-Options: DENY`.

### Corrigido

- **Bloqueio de chamado e cupom no PostgreSQL**: o lock passa a pegar só a linha do chamado e do código promocional, sem o `LEFT JOIN`, e deixa de falhar no `SELECT FOR UPDATE`.

## [2.6.6] - 2026-09-30

Lançamento da versão 2.6.6 do PDL PRO com o dashboard de métricas staff em tempo real e observabilidade, log de auditoria administrativa, cobertura completa de domínios Google na política de CSP e harmonização visual com a identidade do tema.

### Adicionado

- **Dashboard de Métricas Administrativas**: tela de observabilidade em `/panel/admin/metrics` com contadores de registros hoje, logins hoje, receita diária, usuários ativos em 24h, total de pedidos, pedidos pendentes, webhooks falhos e eventos de auditoria em tempo real.
- **Séries diárias de 7 dias**: gráficos compactos de barras para registros e receita com preenchimento determinístico de todos os 7 dias, rótulos resumidos (`DD/MM`), linha base para dias sem movimentação e tooltips informativos com valores e moeda formatados.
- **Log de Auditoria Administrativo**: visualização e filtragem de auditoria em `/panel/admin/audit-logs` com paginação, filtros de ator, método, data e status HTTP.

### Alterado

- **Content-Security-Policy (CSP) Completa para Google Tag Manager e GA4**: inclusão de `https://*.googletagmanager.com`, `https://tagmanager.google.com`, `https://*.google-analytics.com`, `https://www.google-analytics.com`, `https://*.googleadservices.com`, `https://*.google.com` e `https://*.doubleclick.net` na diretiva `script-src` tanto no Nginx (produção e borda) quanto nos cabeçalhos Django, resolvendo o bloqueio de tags pelo Google Tag Assistant em domínios de produção.
- **Paleta visual de observabilidade**: substituição de gradientes roxos genéricos por tons nobres de ouro (`--panel-gold`, `#c5a161` e `#e6c77d`) e esmeralda financeiro (`#7eaa83`), integrando perfeitamente os gráficos e KPIs à identidade visual do painel.

## [2.6.5] - 2026-09-29

Lançamento da versão 2.6.5 do PDL PRO com o configurador de Analytics & Pixels nas integrações administrativas, injeção dinâmica de rastreamento no frontend sem necessidade de rebuild e liberação de CSP para ferramentas de tráfego pago.

### Adicionado

- **Configurador de Analytics & Pixels nas Integrações Administrativas**: nova aba "Analytics & Pixels" em `/panel/admin/integrations` permitindo que superadministradores configurem e validem Google Analytics 4 (`VITE_GTAG_ID`), Google Ads (`VITE_GOOGLE_ADS_ID`, `VITE_GOOGLE_ADS_CONVERSION_LABEL`), Google Tag Manager (`VITE_GTM_ID`), Meta Pixel (`VITE_META_PIXEL_ID`) e TikTok Pixel (`VITE_TIKTOK_PIXEL_ID`), com teste e salvamento a quente sem reiniciar containers.
- **Injeção dinâmica de rastreamento no frontend**: sincronização automática dos IDs de tráfego pago a partir de `/api/v1/public/server/info/`, permitindo que tags configuradas no `.env` ou no painel administrativo passem a carregar imediatamente na SPA sem necessidade de rebuild do bundle em produção.
- **Tutorial de backup no Google Drive**: passo a passo do login pelo `rclone authorize`, agendamento, conferência do pacote, renovação do acesso e problemas comuns (`redirect_uri_mismatch`, `Waiting for code...`, lixeira do Drive), incluído também no ZIP da release.

### Alterado

- **Content-Security-Policy (CSP) para ferramentas de tráfego pago**: inclusão de `https://www.googletagmanager.com`, `https://connect.facebook.net` e `https://analytics.tiktok.com` na diretiva `script-src` tanto no Nginx quanto nos headers do Django.

### Corrigido

- **Barra de progresso do backup no terminal**: o envio e o download mostravam a linha de estatística do agendamento mesmo no terminal, porque o modo era decidido dentro de uma substituição de processo. Agora a barra do rclone aparece no terminal, e o timer/cron continua com uma linha por minuto.

## [2.6.4] - 2026-09-28

Lançamento da versão 2.6.4 do PDL PRO com o `.env` da instalação dentro do backup cifrado (e a recuperação de servidor novo com `restore --env-only`), progresso no envio e no download dos backups e a pergunta do destino do `backup-cloud` tolerante a respostas vazias.

### Adicionado

- **`.env` no backup cifrado**: o pacote do `./setup.sh backup` passa a levar o `.env` da instalação (segredos, `PDL_DATA_ENCRYPTION_KEY`, integrações), apenas quando cifrado com `BACKUP_ENCRYPTION_KEY`, e ele vai junto para a nuvem. A restauração comum não altera o `.env` atual: salva a cópia do backup com permissão 600 e lista só os nomes das variáveis diferentes, avisando quando as chaves do 2FA/LGPD divergem. `./setup.sh restore --env-only` recupera só o `.env` para montar um servidor novo antes do primeiro start. Desligue com `BACKUP_INCLUDE_ENV=false`.

### Alterado

- **Progresso no envio e no download do backup**: no terminal, `./setup.sh backup` e `restore --from-cloud` mostram o tamanho e a barra de progresso do rclone; no agendamento, uma linha de estatística por minuto vai para o journal/syslog.

### Corrigido

- **Destino do backup-cloud aceitando resposta vazia**: depois do assistente do rclone, uma linha vazia na pergunta do destino abortava a configuração. Agora, com um único remote, o destino `<remote>:pdl-backups` é sugerido e Enter o aceita; respostas vazias ou sem `remote:` repetem a pergunta (até três vezes).

## [2.6.3] - 2026-09-28

Lançamento da versão 2.6.3 do PDL PRO com backup na nuvem (Google Drive, Cloudflare R2, S3 e demais destinos do rclone) incluindo banco, mídia e arquivos privados, restauração direto da nuvem, agendamento diário com retenção e a atualização pela release sem reinício duplo dos serviços.

### Adicionado

- **Backup na nuvem com mídia, retenção e agendamento**: `./setup.sh backup` passa a gerar um pacote único e cifrado com o banco, a mídia (temas, uploads) e os arquivos privados LGPD, e envia para Google Drive, Cloudflare R2, S3 e demais destinos do rclone (`./setup.sh backup-cloud configure`). `./setup.sh restore --from-cloud` baixa o último backup (ou um nome escolhido), confere o checksum e restaura banco e arquivos; `--db-only` mantém o comportamento anterior. `backup-cloud schedule` instala o backup diário (timer systemd ou crontab), com retenção configurável de diários e semanais aplicada localmente e na nuvem. Nenhum backup em claro é enviado, e dumps `.dump.enc` antigos continuam restauráveis.

### Corrigido

- **Atualização pela release sem reinício duplo**: o `install.sh` / `install.ps1` deixava o `configure-production` recriar os containers em execução ainda com as imagens da versão anterior e o `.env` novo, antes de o deploy recriá-los de novo com a versão nova. Agora o configurador adia a recriação (`PDL_DEFER_SERVICE_RECREATE=1`) quando o deploy vem em seguida, e a atualização reinicia os serviços uma única vez, sem baixar a imagem antiga. Com `--no-start` o comportamento anterior é mantido.

## [2.6.2] - 2026-09-28

Lançamento da versão 2.6.2 do PDL PRO com o configurador de bônus de recarga na Carteira administrativa (campanhas, faixas progressivas, incentivos de 1ª recarga e PIX e simulador), upload interativo de flyers nos banners, tráfego pago e analytics configuráveis por ambiente com respeito ao consentimento de cookies, abas do painel preservadas na URL e a correção da geração de PIX no checkout Mercado Pago.

### Adicionado

- **Campo Interativo de Imagem / Flyer para Banners Administrativos**:
  - Transformação do campo de texto de imagem em `/panel/admin/banners` (`AdminBannersPage`) em componente interativo completo com alternância entre upload local do dispositivo e URL externa.
  - Área de dropzone com suporte a arrastar e soltar (drag & drop), validação de tamanho (máximo 10MB) e formatos compatíveis (PNG, JPG, JPEG, WEBP, GIF, SVG).
  - Card de visualização imediata com thumbnail real do flyer, dados do arquivo/URL, botão para visualizar em tamanho real, trocar imagem e remover imagem com confirmação.
  - Exibição direta das miniaturas reais dos flyers na listagem do catálogo administrativo (`.admin-banner-thumb`), substituindo ícones genéricos.
  - Atualização do backend em `UpsertStaffBannerUseCase` e `StaffBannersView` com `MultiPartParser` para processar upload de arquivos de imagem e expor campos unificados `image` e `image_url` nas APIs pública e administrativa.
  - Internacionalização completa em `pt`, `en` e `es` em `admin.json`.
- **Configurador de bônus de recarga na Carteira administrativa**:
  - Nova central em `/panel/admin/wallet` (`AdminWalletPage`) para campanhas de recarga, faixas progressivas de bônus e simulação, com estilos dedicados (`wallet-bonus.css`) e os ícones esmaltados `GoldCoinIcon` e `PixBoltIcon`.
  - Campanha sazonal (`CoinPurchasePromo`) com selo visual (`badge`) e modo de empilhamento (`stacking_mode`): `max` aplica o maior entre campanha e faixa; `sum` soma os dois.
  - Incentivos de conversão configuráveis: bônus da 1ª recarga (`first_purchase_active` / `first_purchase_percent`) e bônus adicional para PIX (`pix_bonus_percent`).
  - CRUD de faixas progressivas (`CoinPurchaseBonus`) em `GET/POST/PUT/DELETE /api/v1/staff/bonus-tiers/`, com validação de mínimo, máximo e percentual (0–100).
  - Simulador em tempo real em `POST /api/v1/staff/bonus-simulation/`, com detalhamento por regra (faixa, campanha, PIX e 1ª recarga) sem persistir dados.
  - O valor cobrado no gateway não muda; o bônus continua creditado em `bonus_balance` pela `IPurchaseBonusPolicy`. Migração `wallet.0007_add_bonus_customization_fields`.
  - Internacionalização em `pt`, `en` e `es` em `admin.json`; guia atualizado em [Pagamentos](../integracoes/pagamentos.md).
- **Tráfego pago e analytics configuráveis por ambiente**:
  - Suporte a Google Analytics 4 / Google Tag (`VITE_GTAG_ID`), conversões do Google Ads (`VITE_GOOGLE_ADS_ID` / `VITE_GOOGLE_ADS_CONVERSION_LABEL`), Google Tag Manager (`VITE_GTM_ID`), Meta Pixel (`VITE_META_PIXEL_ID`) e TikTok Pixel (`VITE_TIKTOK_PIXEL_ID`); serviços sem ID ficam desativados.
  - `TrackingRouteListener` registra `page_view` a cada navegação da SPA; cadastro, login, abertura do checkout e recarga confirmada disparam os eventos de conversão de cada plataforma.
  - Integração com o consentimento de cookies (LGPD/GDPR) via `ConsentEnforcementBridge` e Google Consent Mode v2: pixels de marketing respeitam a permissão do visitante, e o Google Tag opera sem cookies quando o consentimento é recusado.
  - Guia em [Tráfego pago](../integracoes/trafego-pago.md) e variáveis documentadas no `.env.example`.

### Alterado

- **Abas do painel preservadas na URL**: a aba ativa passa a ficar em `?tab=` (e sub-abas em parâmetro próprio, como `?pass=` no passe de batalha), sobrevivendo ao recarregamento e a links compartilhados em Carteira administrativa, Integrações, Configurador da loja, Pacotes e cupons, Observação de itens, Inventário, Loja e Passe de batalha. O hook compartilhado `useSearchParamTab` centraliza o comportamento, também adotado pelo Salão de jogos.
- Os testes de interface do frontend aguardam até 5 s por renderizações assíncronas (`asyncUtilTimeout`), eliminando falhas intermitentes sob instrumentação de cobertura e em runners de CI.

### Corrigido

- **Descrição do bônus de recarga no modo `max`**: quando a faixa progressiva supera a campanha, a prévia e o crédito passam a exibir a descrição da faixa vencedora, e não mais a da campanha.
- **Faixas de bônus e banners no painel da equipe**:
  - Valores não numéricos em mínimo, máximo ou percentual das faixas de bônus retornam erro de validação (HTTP 400) sem capturar exceções genéricas; a simulação trata quantidade inválida como zero.
  - Remover o flyer de um banner conclui a limpeza mesmo quando o storage falha ao apagar o arquivo, sem mascarar outros erros.
  - `PUT /api/v1/staff/bonus-tiers/` documentado no OpenAPI com tag, resumo e descrição.
  - Rótulo acessível no seletor de 1ª recarga do simulador de bônus em `/panel/admin/wallet`.

- **Geração de PIX no checkout Mercado Pago**:
  - Correção no callback de envio do Mercado Pago Payment Brick (`mountMercadoPagoBrick` e `WalletPage`), que omitia a identificação do pagador (`CPF`/`CNPJ`), nome e sobrenome na transação via PIX, provocando recusa do backend por ausência de documento e silenciando o erro na tela.
  - Envio obrigatório de `first_name` e `last_name` no objeto `payer` para a API do Mercado Pago em `MercadoPagoGateway`, com fallback para os dados da conta autenticada em `ProcessPaymentUseCase` e `ProcessPaymentOrderView`.
  - Tratamento de exceções e exibição de toast com mensagem de erro detalhada da recusa do gateway em `WalletPage`.

## [2.6.1] - 2026-09-27

Lançamento da versão 2.6.1 do PDL PRO trazendo suporte a alternância de conta ativa no Mercado de Personagens e Leilões, divisão do seletor da Caça do Dia em seletores dedicados de Conta e Personagem com tratamento gracioso de estado vazio, e novas ilustrações temáticas exclusivas em alta definição no estilo dark fantasy para todos os cards de resumo e atalhos do painel.

### Adicionado

- **Suporte à troca de conta de jogo no Mercado e Leilões**:
  - Seletor de conta de jogo nos formulários e cabeçalhos de `/panel/marketplace` (`MarketplacePage`) e `/panel/auctions` (`AuctionPage`), sincronizado bidirecionalmente com o contexto global `useActiveAccount()`.
  - Formulários de anúncio de personagens (`MarketplaceSellForm`), criação de leilões (`AuctionCreateForm`) e ofertas (`AuctionDetail`) passam a respeitar e filtrar os personagens associados à conta ativa selecionada.
  - Invalidação automática das consultas de itens e personagens no TanStack Query ao alternar de conta ativa em `ActiveAccountContext`.
- **Seletores independentes de Conta e Personagem na Caça do Dia**:
  - Substituição do seletor único da Caça (`/panel/rewards?tab=hunt`) por dois componentes de seleção dedicados: **Conta de jogo** e **Personagem**, permitindo alternar de conta e navegar entre seus personagens com sincronismo à conta ativa global.
  - Resolução automática do primeiro personagem da conta pelo backend e frontend quando nenhum personagem for informado explicitamente na consulta da Caça.
- **Artes temáticas exclusivas para cards de resumo e atalhos do painel**:
  - Criação e integração de 13 ilustrações de alta definição no estilo dark fantasy Lineage 2 dedicadas a cada assunto do painel (`/panel`):
    - *Cards de resumo (`DashboardSummary`)*: Nível da Jornada (`summary-level`), Carteira (`summary-wallet`), Fichas (`summary-chips`), Itens na Bag (`summary-bag`), Personagens (`summary-characters`), Contas L2 (`summary-accounts`), Conquistas (`summary-achievements`) e Proteção (`summary-security`).
    - *Cards de atalho (`DashboardShortcuts`)*: Meu Perfil (`shortcut-profile`), Conta L2 (`summary-accounts`), Inventário (`shortcut-inventory`), Carteira (`summary-wallet`), Loja (`shortcut-shop`), Jogos (`shortcut-games`) e Admin (`shortcut-admin`).
  - Registro de tokens CSS `--theme-art-panel-*` no `applyThemeSurfaceVars` em `assets.ts`, permitindo remapeamento customizado por pacotes ZIP de temas de clientes.
  - Atualização dos seletores `[data-art]` em `panel.css` com gradientes escuros translúcidos preservando contraste, nitidez e legibilidade da tipografia e ícones.

### Alterado

- **Tratamento de estado vazio na Caça do Dia sem personagens**:
  - `GetHuntDetailsUseCase` no backend passa a responder com HTTP 200, `character: None` e lista de missões vazia quando a conta selecionada não tiver personagens criados no servidor Lineage, em vez de disparar erro de validação 400 (`ValidationDomainError`), respeitando a diretriz de que estado vazio não é erro.
  - A interface de Caça (`HuntSection`) preserva o cabeçalho herói e os seletores de conta acessíveis e renderiza o componente compartilhado `<EmptyState>` com orientações claras para o jogador criar um personagem no jogo ou selecionar outra conta, eliminando o banner vermelho de erro.
  - Invalidação de cache TanStack Query no resgate de missões (`useProgramAction`) rigorosamente escopada para `[['hunt', selectedAccount, selectedCharId]]`.
  - Internacionalização completa em `pt`, `en` e `es` dos rótulos dos seletores e mensagens de estado vazio da Caça em `panel.json`.

### Corrigido

- Remoção de estilos inline em `HuntSection` e eliminação de fallback redundante para `query.error`, preservando a consistência visual com os tokens do tema e componentes compartilhados de feedback (`ErrorNotice` para falhas reais de rede/servidor e `EmptyState` para ausência de registros).
- Ajustada contagem de consultas no teste de integração do gateway Lineage Dream v3 para personagens.

## [2.6.0] - 2026-09-26

Lançamento da versão 2.6.0 do PDL PRO trazendo o novo sistema de banners informativos e promocionais, gestão e grade de 7 vagas para personagens, modal de checkout da carteira com Mercado Pago Bricks/PIX em alta fidelidade e paridade aprimorada para servidores Lineage 2 (Lucera 2).

### Adicionado

- **Sistema de Banners Informativos e Promocionais**:
  - Módulo completo de banners com suporte para exibição em Landing Page (`landing`), Página de Lançamento / Coming Soon (`coming_soon`), Painel do Jogador (`panel`) e exibição global (`all`).
  - Suporte a internacionalização completa (`pt`, `en`, `es`), agendamento por período (`starts_at`, `ends_at`), prioridade de ordenação (`priority`) e controle de frequência por sessão (`show_once_per_session`).
  - Renderização rica de modal (`BannerModal`) com suporte a imagem de capa, texto formatado, botão de ação com link e fechamento estilizado com backdrop blur sem cortes de layout.
  - Painel administrativo dedicado em `/panel/admin/banners` (`AdminBannersPage`) com listagem, paginação, ativação/desativação rápida e modal de edição/criação completo.
  - Endpoints públicos em `/api/v1/public/banners/` e restritos à equipe em `/api/v1/staff/banners/`, desacoplados por injeção de dependência e portas de domínio.
- **Gestão de Personagens e Grade de 7 Vagas**:
  - Limite estrito de 7 personagens por conta de jogo (`max_slots: 7`) aplicado e validado no backend (`CharacterLimitReachedException`) e refletido na interface.
  - Visualização em grade fixa de 7 slots em `/panel/accounts`: personagens existentes exibidos com avatar, nível, classe e status; vagas não preenchidas exibidas como "vazias" com atalho direto de criação.
  - Modal de criação de personagens (`CreateCharacterModal`) com suporte a escolha de raça/classe, validação de regras de apelido e pré-visualização responsiva.
- Compatibilidade de schema do banco Lineage 2: rotina automática `ensure_columns()` no `SqlAlchemyLineageGateway` para verificar e adicionar colunas ausentes (`email`, `created_time`, `linked_uuid`) na tabela `accounts` de forma transparente em tempo de execução, comando management `prepare_lineage_database` (com flag `--with-exchange`) e verificação integrada ao probe do configurador de integrações.
- Suporte explícito ao alias de hash `whirlpool2` em `LineagePasswordHasher` (`LINEAGE_PASSWORD_ALGO=whirlpool2`), alinhando o PDL PRO às convenções de configuração do loginserver da Lucera 2.
- Tutoriais de integração em [docs/tutoriais/](../tutoriais/README.md).
- [Fonte única](../projeto/fonte-unica.md): mapa canônico (segurança, ops, tutoriais) e callouts GitHub.
- [Economia do jogador](../funcionalidades/economia-jogador.md): carteira, loja, marketplace e leilão.
- Índice de [histórico](README.md) para registros datados.

### Alterado

- Checkout de recarga na Carteira (`/panel/wallet`): fluxo de "Meios de pagamento", documento do pagador (CPF/CNPJ), Mercado Pago Bricks, Stripe e resultado do PIX migrados para modal dedicado (`WalletCheckoutModal`), eliminando a expansão inline e a perda de contexto na tela.
- Estilização e identidade visual do Mercado Pago Bricks: integração de `customVariables` com o design system do PDL PRO (paleta escura obsidiana e botões em ouro `--panel-gold`), máscara/formatação de documento e tela dedicada de PIX com QR code em alta fidelidade e cópia rápida.
- Configurador de integrações SMTP (`/panel/admin/integrations`): campo `EMAIL_BACKEND` substituído por seleção intuitiva entre SMTP Real (Produção), Console/Log (Mock de desenvolvimento), Desativado e Memória, com alertas contextuais quando em modo Mock e feedback descritivo no probe de teste.
- Documentação só em Markdown: removidos PDFs de migração e scripts em `docs/_pdf/`.
- Auditorias Python movidas de `desenvolvimento/` para `historico/`.
- Todos os `.md` de `docs/` passam a ter chrome padrão (índice, fonte única) e `> **Atualizado:**` com a data da revisão. Registros de `historico/2026-*` ficam marcados como arquivo.
- Índice e guias de operação usam callouts; segurança operacional deixa de ser repetida na implantação avançada.
- Release como caminho recomendado; exemplos com `seudominio.com`.
- [CHANGELOG.md](../../CHANGELOG.md) da raiz expandido com explicação da política de versionamento e ponteiro canônico.

### Corrigido

- Issue #2 — Compatibilidade de equipamentos em `items.slot` (Lucera 2): atualizada a consulta `list_character_equipment` no dialeto `lucerav2` para utilizar a coluna `slot` (padrão das distribuições Lucera 2) com contingência automática no gateway para `loc_data AS slot` (`list_character_equipment_fallback`) em schemas legados.
- Issue #1 — Suporte a lojas offline em `character_trade_lists` (Lucera 2): adaptado o dialeto `lucerav2` para ler lojas offline de `character_trade_lists` e `character_variables` (marcador `offline`, `storemode` ativo `1` venda, `3` compra, `4` manufatura e títulos em `sellstorename`/`buystorename`/`manufacturename`) com fallback transparente para `character_offline_trade` e resposta controlada `available: false` na ausência de ambas as tabelas.
- Paridade de consultas SQL entre Lucera 2 e Dream v3: adicionada a consulta `list_character_equipment` ao catálogo `lucerav2` habilitando exibição de itens equipados em inventário, leilões e mercado de personagens; restritas exclusão e decremento de itens a `INVENTORY` e `WAREHOUSE`; e incluído `tax_percent` na consulta de `siege`.
- Diagnóstico e visibilidade de falhas SMTP no envio de e-mails: adaptador `DjangoMailer` agora captura e registra exceções em log estruturado (`logger.exception`) em caso de recusa de conexão ou autenticação pelo servidor de e-mail, preservando a proteção contra enumeração de contas na API pública.
- Falso positivo de `REDIS_PASSWORD` ausente no status de segredos (`/panel/admin/secrets`): expostos atributos `REDIS_URL` e `REDIS_PASSWORD` nas configurações Django e adicionados fallbacks de leitura de `settings.CACHES` e variáveis de ambiente.
- Alerta de reinicialização pendente (`restart_required`) no painel de segredos passa a considerar o horário de inicialização do processo (`PROCESS_BOOT_TIME`), limpando o aviso automaticamente após a reinicialização dos containers.
- Bloqueio de inicialização do Mercado Pago Bricks na carteira (`/panel/wallet`): adicionados domínios CDN do Mercado Livre/Mercado Pago (`*.mlstatic.com`, `http2.mlstatic.com`, `*.mercadolibre.com`) e permissão de scripts inline exigida pelo SDK na política Content-Security-Policy do Nginx e Django.
- Ícone de menu no Django Jazzmin: adicionado o ícone FontAwesome correspondente para o modelo de Banners (`content.banner: fas fa-image`).
- Botão de fechar do BannerModal: corrigido posicionamento e corte de borda causado por `overflow: hidden`, garantindo visibilidade total do botão em resoluções desktop e mobile.

## [2.5.12] - 2026-09-25

Configurador admin de integrações (Fernet + hot-apply), consolidado em
**25 de setembro de 2026**.

### Adicionado

- Configurador admin de integrações em `/panel/admin/integrations` (abas
  Pagamentos, Lineage/Game, SMTP/Push, OAuth/Auth, Denkynho, S3/R2, Sentry):
  blobs Fernet, hot-apply, probes e mídia S3-compatível (R2) via
  `django-storages`/`boto3`. Guia:
  [Integrações admin](../operacao/integracoes-admin.md).

### Alterado

- O head do SPA aplica o overlay completo do tema ativo em runtime: title/OG/Twitter,
  apple-mobile, todos os favicons/`apple-touch`/`mask-icon` e `theme-color` a partir
  de `metadados.json` + assets (o `index.html` continua só o shell de boot).
- Settings de e-mail passam a declarar `EMAIL_HOST` / `EMAIL_PORT` / TLS / usuário /
  senha no boot; o overlay do painel pode sobrescrevê-los em runtime.
- Integrações passam a cobrir também `PAYMENT_METHODS` / webhook / `COINS_PER_USD`,
  `VAPID_*`, `FAKE_PLAYERS_*`, `WEBAUTHN_*`, `DENKYNHO_*`, `USE_S3`/`AWS_*` e
  `SENTRY_*`.

## [2.5.11] - 2026-09-25

Soft-rotate de segredos e fallback de Ajuda para Atendimento, consolidados em
**25 de setembro de 2026**.

### Adicionado

- Soft-rotate de `SECRET_KEY` com `SECRET_KEY_FALLBACKS`, prune, MultiFernet
  (`PDL_DATA_ENCRYPTION_KEY_FALLBACKS`), HMAC estável `PDL_DATA_HMAC_KEY`,
  fallbacks de backup, painel `/panel/admin/secrets`, jobs auditáveis,
  `manage.py apply_secret_rotations` e Beat `secret-maintenance`. Guia:
  [Rotação de segredos](../operacao/rotacao-de-segredos.md).

### Alterado

- Com o recurso Ajuda (Denkynho) pausado e Atendimento ativo, o item **Ajuda** do
  menu do painel permanece e aponta para `/panel/support`, inclusive com o selo de
  chamados aguardando resposta. O mini-mascote da barra superior também some.
  Guia: [Ajuda e Denkynho](../funcionalidades/ajuda.md).

### Corrigido

- Typecheck da tela admin de segredos (`apiErrorMessage` com fallback) e lint
  ruff dos adaptadores de rotação, para restaurar o CI de qualidade.

## [2.5.10] - 2026-09-24

Coming Soon sem reabrir a contagem ao pedir Início, consolidado em
**24 de setembro de 2026**.

### Alterado

- Com Coming Soon ativo, os atalhos de Início (menu, marca, rodapé, temas, login
  fechado e “voltar ao site”) apontam para `/home` também para visitante, não só
  para quem já entrou — evita reabrir a contagem regressiva a cada “home”.

## [2.5.9] - 2026-09-24

Identidade do chrome público pelo nome do servidor, overlays i18n no ZIP do
tema e administração dos pacotes de recarga (BRL/USD) com catálogo visual,
consolidados em **24 de setembro de 2026**.

### Adicionado

- Pacotes de tema podem declarar overlays i18n em `locales/{pt,en,es}.json`
  (`"locales": "locales"` no `theme.json`). A SPA faz merge profundo sobre
  `auth`/`public`/demais namespaces ao ativar o tema.
- Administração SPA **Pacotes de recarga** (`/panel/admin/coin-packages`) para
  criar/editar/remover pacotes da carteira com preços **BRL** e **USD**.

### Alterado

- Tela **Pacotes de recarga** no admin: formulário com métricas BRL/USD e catálogo
  em cards no estilo da carteira (prévia visual, selos e status).
- Header, rodapé, aria da marca e copyright da área pública passam a usar o
  **nome** (e o slogan) configurados em **Painel → Administração → Painel e
  servidor**, em vez de “PDL PRO” fixo no chrome.

## [2.5.8] - 2026-09-23

Controles de acesso do Coming Soon, tela admin própria e telas de
“ainda não liberado” no cadastro/login/L2, consolidados em
**23 de setembro de 2026**.

### Adicionado

- No Coming Soon, controles separados para **criar conta no site**, **login só
  staff** e **criar conta L2**, com mensagens `COMING_SOON_*_RESTRICTED` e
  bloqueio na API (cadastro, OAuth, login e registro L2).
- Tela admin própria **Coming Soon** (`/panel/admin/coming-soon`), separada de
  **Painel e servidor** (antes os dois cards do hub abriam a mesma página).

### Alterado

- Com cadastro, login de jogador ou conta L2 fechados no lançamento, as telas
  públicas passam a mostrar o aviso de fase não liberada em vez do formulário.

### Corrigido

- O `Select` deixa de rolar a página no primeiro clique ao focar o listbox.
- **Proteção contra IP Spoofing**: extração segura de IP do cliente via `extract_client_ip` respeitando o número de proxies confiáveis (`TRUSTED_PROXY_COUNT`) na auditoria de staff e no consentimento LGPD de termos.
- **Proteção contra Timing Attack no Hasher Lineage 2**: comparação de hash em tempo constante com `hmac.compare_digest`.
- **Cookies de Sessão Seguros**: garantia da flag `Secure` na invalidação de cookies JWT (`clear_auth_cookies`) em conexões HTTPS.
- **Rate Limiting e Bloqueio de 2FA**: limitação de taxa dedicada (`TwoFactorRateThrottle`), bloqueio após 5 tentativas incorretas e prevenção contra replay de desafio 2FA.
- **Rate Limiting e Proteção contra Spam de Redefinição de Senha**: limitação de taxa (`PasswordResetRateThrottle`), proteção de confirmação (`LoginRateThrottle`) e cooldown por e-mail.

## [2.5.7] - 2026-09-23

Coming Soon com personagens laterais e redes configuráveis, catálogo de
20 templates públicos clássicos, seletor de template no Classic e nos
temas instalados, e Gemwright no Classic com casco de portal,
consolidados em **23 de setembro de 2026**.

### Adicionado

- Na **Coming Soon**, a staff liga/desliga os personagens laterais e escolhe
  quais redes sociais (WhatsApp, Facebook, Instagram, YouTube, Discord) aparecem abaixo
  do contador — só URLs HTTPS preenchidas entram na barra, lado a lado.
- Catálogo de **20 templates públicos clássicos** (Vesperlyn, Gemwright,
  Ironspine, Ashen Ledger, Warhorn, Ironpatch, Laurelwake, Meridian, Twinwake,
  Cartograph, Classing, Parchment, Obsidian, Hearthspire, Goldleaf, Lampmarket,
  Bracket, Eventide, Wayfarer, Watchfire). O `theme.json` escolhe o layout pelo
  nome; `portal-v1` e `club-v1` continuam como aliases.
- Nos temas já instalados **e no PDL Classic**, a staff escolhe o template
  do catálogo (`POST /staff/themes/<id>/template/` ou
  `POST /staff/themes/default/template/`) sem reenviar o ZIP. Marca, textos
  e artes ficam no pacote. Pacotes só-CSS e o Classic recebem um contrato
  mínimo montado com o nome do tema.
- Os layouts do Classic preenchem hero, CTA e features com enquadramentos
  de cenas completas do tema (`home/*-v2`, portões de `coming-soon`, `bg/4`),
  sem colar PNG de personagem e sem trocar logo, brasão ou paleta.

### Alterado

- O contrato de `presentation.renderer` deixa de ser só dois ids de versão.
  A camada vive em `frontend/src/theme/templates/` e
  `backend/apps/themes/application/template_catalog.py`.
- No **PDL Classic**, o template **Gemwright** deixa de renderizar o HTML do
  portal sem casco: hero em tela cheia, cards de cena e CTA usam os tokens e
  o brasão do tema original. O countdown do portal Valorem não entra nessa
  home. O casco passa a um header em duas faixas (navegação numa linha),
  painel central com kicker e dois CTAs, e cards com a cena por baixo do
  título.

### Corrigido

- O véu escuro do `body` na landing deixava de passar clique para CTA,
  pilares e o restante das seções abaixo do hero.
- No **Vesperlyn** (club), login e cadastro deixavam o wordmark, o título
  de 72px e os campos sem casco. O formulário volta a um cartão central
  sobre a arte do layout. O brasão do login fica no centro do casco; o
  círculo do rodapé leva o mesmo brasão e aponta para a landing.
- No **Hearthspire**, a taverna abre pelo mural. O título de notícias
  deixa de aparecer duas vezes, as regras da casa vêm depois dos cards
  e o banner que repetia a home sai.
- No **Obsidian**, o palco ocupa a tela: brasão e os dois atos.
  O banner que repetia o mesmo título sai. Sem notícia, o ticker não aparece.
- No **Parchment**, o manuscrito continua numa coluna estreita. O
  título perde a foto, o capítulo que só repete o nome do tema sai, e o
  fecho é o botão no fim do texto, não outro banner.
- No **Classing**, a home vira uma seleção de caminho: três retratos
  em tela cheia, sem o quadro usado nos outros layouts. O pilar que só
  repete o nome do tema sai, e o CTA deixa de ser um segundo banner.
- No **Cartograph**, o mapa, as regiões e os números do servidor ficam
  no mesmo quadro. O CTA deixa de repetir o título quando é o mesmo da
  legenda, e o rodapé centraliza o brasão e os links.
- No **Twinwake**, os dois caminhos ficam no mesmo quadro, com o
  mesmo botão dourado. A frase da home não se repete no lado do download
  nem num segundo CTA, e o rodapé centraliza os links.
- No **Meridian**, o códice alinha com a largura do header: abertura
  com o brasão, números numa faixa, capítulos sem repetir a frase da home
  e o ranking dentro do quadro.
- No **Laurelwake**, o hall fica só com o pódio dos três primeiros.
  A tabela deixa de repetir os mesmos nomes, e o rodapé centraliza os links.
- No **Ironpatch**, o launcher vira um quadro: download e notas do cliente
  no painel, cards sem repetir o título da home, ranking dentro do quadro
  e o rodapé centralizado.
- No **Warhorn**, a sala de guerra vira um quadro: o relógio de 2099
  some, os números do servidor ficam numa faixa e o ranking deixa de
  ocupar a página solto. O Download do hero acompanha o botão principal.
- No **Ashen Ledger**, a data sai do header e vai para a manchete. Notícias
  e cards ficam na coluna principal; o ranking fica na lateral. O Download
  do catálogo deixa o sprite fixo e alinha com Minha Conta.
- No **Ironspine**, o botão Minha Conta fica na mesma linha e na mesma
  altura do idioma e do Download.
- No **Ironspine**, banner, menu, poço e CTA passam a um quadro só.
  O ranking deixa de vazar a coluna e o rodapé centraliza marca e links.
- No **Ironspine**, o menu esquerdo herdava o `space-between` da navegação
  clássica, o wordmark apontava para `logo-text.png` (ausente no Classic) e
  o Download usava o sprite fixo de 247px. O banner passa a ser a cena do
  layout, com logo do tema e colunas alinhadas no topo.
- No **Gemwright** do Classic, o brasão do hero ficava fora do palco: o
  símbolo de 184px transbordava a caixa de 120px e o kicker cortava o selo.
  Palco e símbolo passam a caber juntos, com o texto abaixo.
- No **Gemwright** do Classic, o hero herdava `max-width: 720px` do CSS
  global, o countdown dummy de 2099 aparecia na home e o CTA usava
  `cta-banner.jpg` (dois motivos na mesma faixa) em vez da arte do layout.
  O rodapé volta a um único brasão.

## [2.5.6] - 2026-09-20

Painel e admin do Saga Club sem foto de fundo, splash só com o brasão
e header do `club-v1` no chrome clássico, consolidados em **20 de setembro de 2026**.

### Alterado

- No tema Saga Club, painel e admin deixam de usar foto de fundo: só
  preto, ouro, degradê e glow. As imagens continuam nas áreas públicas
  (home, auth, coming soon, Info e Rankings).
- O splash HTML e o overlay de rota do tema Saga ficam só com o
  brasão grande no losango. O wordmark some nos dois loaders.
- O header do `club-v1` volta ao chrome original do portal: select de
  idioma, Minha conta e Download com as placas e o recorte clássicos.
  O JOGAR AGORA permanece só no hero.

### Corrigido

- O brasão S do Saga Club ganha gravura no metal e fundo transparente,
  sem a placa branca atrás do selo.
- No tema Saga Club a home clássica fica só com o fundo dos destaques,
  sem a elfa flutuante no centro.
- O primeiro paint não mostra mais a página sem CSS: o `#root` fica
  oculto enquanto o splash HTML cobre a tela, e o overlay só some
  depois das folhas públicas/painel e da folha do tema instalado.
- O splash do loader voltava ao brasão clássico quando o pacote ativo
  publicava o `pdl-symbol` com `?v=` de cache-bust. O chrome aceita essa
  query curta e mantém o selo do tema.

## [2.5.5] - 2026-09-20

Renderer `club-v1`, identidade Saga Club e painel sem teto de 1480px,
consolidados em **20 de setembro de 2026**.

### Adicionado

- Renderer homologado `club-v1` para landings cinematográficas (wordmark,
  dois CTAs, faixa de stats, cards com arte e doca notícia/CTA/ranking).
  O `portal-v1` continua o portal de gemas; o tema escolhe o layout no
  `presentation.renderer`.

### Corrigido

- O `accent-chrome` deixa de abrir `theme-packages/saga` na CI: o pacote
  fica fora do Git, então o caso do Saga só roda quando o ZIP local
  existe. O chrome estrutural e o Classic continuam obrigatórios.
- No `club-v1`, o `nav` do header deixava de herdar a SiteNav clássica
  (`position: fixed` + barra preta): o wordmark e as ações sumiam e um
  blob dourado aparecia à esquerda do menu.
- Com sessão aberta, o header do clube repetia **Dashboard** no link de
  conta e no CTA dourado. O ouro volta a ser o JOGAR AGORA do hero.
- A faixa de pilares e a doca (notícias, CTA e ranking) do `club-v1`
  deixa de parecer três caixas soltas: cartões numerados, títulos mais
  curtos e ações de texto no cabeçalho.

### Alterado

- O tema Saga ganha um brasão de selo (estrela, louro e o dragão de
  pedra) e três variações da marca, todas sem fundo: wordmark no loader
  e ícone no favicon. O selo vai ao hero, ao rodapé e ao crest do
  loader; o wordmark do splash e do login fica só com o nome, sem o
  dragão ao lado. O header do `club-v1` fica só com menu e ações, sem
  wordmark. Login e cadastro do `club-v1` usam as placas do tema
  (`--theme-button-primary` / `--theme-button-secondary`) no tamanho do
  auth clássico, com o formulário mais espaçado e o aceite de termos
  alinhado, com o checkbox na mesma linha do texto. No painel, as
  placas do Saga deixam de inflar altura e padding — o tamanho volta
  ao botão compartilhado. O shell do painel Saga deixa de travar em
  1480px, fica com 12px de margem lateral e acompanha a largura da
  tela; a folha instalada recarrega com `?v=` para não ficar CSS
  antigo. Os botões do
  pacote (`1` / `2` / `3`)
  passam à mesma pedra dourada rachada da marca — placa ouro, placa
  obsidiana e aba — sem as escamas carmesim. A paleta do chrome volta
  ao ouro (`--theme-accent`). No hero, o clube segue o Classic (emblema,
  título, dois CTAs e scroll) sobre o castelo, sem personagem.

## [2.5.4] - 2026-09-19

Identidade pública dinâmica (`.env`, admin e `metadados.json` do tema) e
chrome estrutural no acento do pacote ativo, consolidados em
**19 de setembro de 2026**.

### Adicionado

- Identidade pública do site (nome, SEO, Open Graph, Discord e trailer)
  passa a ser dinâmica em três camadas: `.env`,
  **Painel e servidor** e `metadados.json` do tema, apontado por
  `theme.json`. O merge é env → tema → admin. A SPA atualiza title e
  tags Open Graph sem rebuild.

### Alterado

- Os guias de [distribuição](../operacao/distribuicao.md) e
  [implantação](../operacao/implantacao.md) ensinam o fluxo atual em passos:
  latest, `./setup.sh nginx`, administrador, FTP do launcher e atualização no
  mesmo diretório.
- O chrome estrutural (Coming Soon, painel, auth, header, loader e páginas
  públicas) passa a usar `--theme-accent` / `--panel-gold` em vez de ouro
  clássico fixo, para o pacote ativo pintar todas as superfícies. O botão
  Download e os fundos de Info/Rankings leem `--theme-button-tab` e
  `--theme-art-bg-1` / `--theme-art-bg-5`. No painel, segurança e loja
  deixam o ouro cravado (`#e1bd70`, `rgba(218,174,81)`), as barras de
  progresso do painel, do help nativo, do Denkynho, do battle/fragmentos
  e as thumbs de scroll leem `--theme-accent` / `--panel-gold`. Os heróis
  do admin passam a ter `data-theme-part` e `--theme-art-bg-*` (hub,
  suporte, segurança e observação), e o `html.pdl-panel` deixa de
  sobrescrever o acento do pacote.
- Pacote de cliente não entra em `frontend/src/`. A suíte cobre o chrome
  estrutural e o Classic; o ZIP do tema se instala pelo painel.

### Corrigido

- Pacote de tema ativo no banco e presente no volume, mas `/media/themes/`
  respondia **403**: o Django grava como `appuser` e o Nginx do `web` lê com
  outro uid. A publicação do ZIP e o entrypoint da imagem liberam `a+rX`
  no boot, sem comando manual no servidor.
- A suíte do frontend no CI deixa de depender de manifesto de pacote de
  cliente em `src/`.
- Os balões do Denkynho (chat, status e o selo do nome) ainda
  pintavam pergaminho e ouro clássicos (`rgba(84,58,28)`,
  `#f0d78a`). Passam a `--theme-surface` / `--theme-accent` do
  pacote ativo.
- O play do trailer da home ainda pintava marrom clássico no hover
  (`rgba(190,129,48)`). O botão e o hover leem `--theme-bg-deep` /
  `--theme-accent` do pacote ativo.
- O Sair do rodapé do menu do painel deixava de usar o `Button` padrão: no
  Classic virava um círculo sem a arte do tema e, no Cruma, a textura
  `btn-primary` / `btn-secondary` esticava nesse disco e virava um
  “tambor”. A ação volta a ser o botão compartilhado (`ghost` + `sm`)
  ao lado do avatar e do nome, com o rótulo visível e a arte do pacote
  ativo.
- No perfil, a borda do avatar e os ícones do Resumo (e os fatos do
  herói) ainda pintavam ouro clássico (`#d6ad55`, `#d9ae59`). Passam a
  ler `--panel-gold` / `--panel-gold-bright` do pacote ativo. Na
  segurança, sessões, passkeys e contas ligadas também deixam o
  `#d9ae59` e leem o acento. No marketplace, o paperdoll (moldura,
  cantos e slots) e o herói deixam o parchment (`rgba(198,176,130)`,
  `#2a2620`) e leem `--panel-gold` / `--theme-bg-deep`. A janela de
  Skills (abas Ativas/Passivas, grupos e fold) deixa o ouro L2
  (`#b7aa8f`, `#d7c28a`) e usa o mesmo chrome das abas de inventário.
- No tema Cruma, os baús de `/panel/games` repetiam o frame fechado
  (comum/raro/épico) e deixavam buracos brancos na pedra; o épico
  ainda sentava num plinto. Os 12 WebP passam a ter poses fechado,
  entreaberto e aberto na paleta ciano-esmeralda, sem pedestal.
- No tema Cruma, o `theme.css` do portal centralizava `.site-footer` e deslocava
  os títulos (Explorar, Conta, Legal) das colunas do rodapé clássico. O estilo
  do portal fica só em `.portal-shell` e o layout público trava `text-align: left`
  nos títulos.
- Temas com acento ciano/verde deixavam o quadro da Coming Soon e boa parte do
  painel dourados porque as folhas estruturais ignoravam os tokens.
- Cartas do painel (`.card`, registros do passe como «Temporada Low Rate»)
  ainda pintavam um fundo marrom clássico (`rgba(31,26,19)` / `rgba(8,7,5)`)
  por cima do acento do pacote. O `body::before` e o herói do hall
  (`.panel-welcome`) também deixavam um véu âmbar/marrom no tema ativo.
- Na home, o card de Guias (e os de Crônica/Temporada) usava `clip-path` em
  chanfro e altura fixa de 320px, o que cortava a lista e a área do card.
  A seção agora cresce com o conteúdo, sem recorte.
- O splash HTML e o overlay React da SPA mostravam o mesmo «Preparando sua
  jornada» em sequência. No primeiro boot fica só o splash; o overlay entra
  nas navegações seguintes.
- O splash de boot seguia o ouro clássico mesmo com outro tema ativo. Agora
  ele pinta o brasão e o acento do pacote (`--theme-accent` / `pdl-symbol`).
- O splash HTML e o overlay de rota voltam ao layout clássico com
  losango (emblema, wordmark, texto e barra), no acento do tema.
- O card do tema ativo no admin usava verde sálvia fixo (borda e selo
  ATIVO). Agora segue `--theme-accent`: ouro no Classic e acento do
  pacote no Cruma. O splash do tema `default` também ignora acento
  residual e volta ao ouro clássico.
- Na home, o pódio de clãs, a lista 4º/5º e os tiles de ranking ainda
  tinham moldura marrom clássica (`#3d3223` / `#8d775a`). A borda lê
  `--theme-accent`; o mesmo vale para o pódio e a tabela de `/rankings`.
- A faixa de Apoiadores da home ainda pintava parchment
  (`#1b160e` / `rgba(28,22,12)`). O fundo lê `--theme-bg-deep` com um
  véu do `--theme-accent`.
- Em Informações, o glow do herói ainda era âmbar
  (`rgba(191,121,39)`) e os cards/nav usavam parchment. O véu, o
  quadro e as placas leem `--theme-bg-deep` / `--theme-accent`; o
  mesmo glow some de Rankings.
- Títulos e valores ainda pintavam ouro clássico (`#f0d28c`,
  `#f0d18b`, `#e6c77d`) em Informações, Rankings, wiki, tops e
  painel. Esses textos leem `--theme-accent` / `--info-gold` /
  `--rank-gold` / `--panel-gold-bright`.
- O hover da FAQ e das listas públicas ainda usava glow `orange`.
  O brilho e a borda da accordion leem `--theme-accent`; o mesmo
  vale para auth, cookies e o nav clássico.
- Os losangos da FAQ (`#725d42`) e as molduras de cookies/legais
  (`#3d3223`) ainda eram parchment. Também as molduras clássicas
  da home em `main.css`.
- No roadmap público, o selo «Em andamento» ainda pintava ouro
  clássico (`#d9bb70`). O aviso dos programas lê `--theme-warn` e,
  se o pacote não definir, `--theme-accent`.
- No painel/admin, selos OFF/REMOTE, o código dos jogos, o rótulo
  de prioridade do suporte e a barra ativa da fila ainda usavam
  ouro cravado (`#d6a767`, `#bea769`). Passam a `--theme-accent`.
- O tema Cruma passa a publicar o hero da elfa em `images/video.mp4`
  e o recorte vertical `images/video-mobile.mp4` (720×1280), com
  posters novos no lugar da torre Classic. O instalador de pacotes
  aceita `.mp4` para esses assets.
- A Coming Soon ainda pintava o quadro, o véu e os cantos com âmbar/marrom
  clássico. O painel, a névoa e o seletor de idioma leem `--theme-surface`
  e `--theme-accent`.
- Na Coming Soon, a personagem da frente esquerda (Cruma) ficava bem menor
  que o resto da party: o PNG tinha folga no quadro e o CSS usava 62/68vh.
  O recorte preenche a arte e as frentes acompanham a escala das demais.
- A Coming Soon ganhou névoa no rodapé (acento do tema) e a arte do
  `assault-raider` do Cruma foi refeita em alta, sem o upscale que
  deixava a personagem mole. No assalto, a vanguard fica na frente da
  raider. O botão Entrar deixou o glow `orange` e pulsa no acento do
  tema. O `theme.css` do Cruma em media passa a declarar o mesmo glow e
  o `--launch-panel` da Coming Soon.
- Os cards de Crônica/Castelos/Fama da home clássica ainda usavam moldura
  `#3d3223` e véu `rgba(8,6,4)`. A faixa lê `--theme-surface` /
  `--theme-bg-deep`, e o `theme.css` do Cruma em media reforça o mesmo.
  O fundo da seção ainda puxava o `bg/2.jpg` clássico (névoa marrom);
  agora lê `--theme-art-bg-2` (templo ciano no Cruma).
- O rodapé público e o select de idioma ainda usavam parchment/`#12100c`.
  Fundo, trigger e lista leem `--theme-bg-deep` / `--theme-surface`; o
  `theme.css` do Cruma em media reforça o mesmo.

## [2.5.3] - 2026-09-18

Comandos de máquina do PDL 1 no `setup.sh` da release: Nginx e FTP, cada um
num arquivo só, consolidados em **18 de setembro de 2026**.

### Adicionado

- `./setup.sh nginx` instala o Nginx da máquina e grava um único site
  (`scripts/nginx/pdlpro.conf.template`) com HTTP, HTTPS, WebSocket e ACME.
  Let's Encrypt entra com `certbot certonly --webroot` e não reescreve o arquivo.
  No PDL 1 isso era `install-nginx.sh` + `nginx-proxy.sh`.
- `./setup.sh ftp` instala o vsftpd e grava um único `vsftpd.conf`
  (`scripts/ftp/vsftpd.conf.template`) para o launcher. `--http` publica a
  mesma pasta com index no Nginx. No PDL 1 isso era `setup-ftp.sh` +
  `setup-nginx-launcher.sh`.

## [2.5.2] - 2026-09-18

Cifra em repouso, códigos de recuperação 2FA, dumps PostgreSQL cifrados, sanitização de
webhooks, TLS opcional no MySQL do Lineage, hall do painel e Coming Soon cinemático,
consolidados em **18 de setembro de 2026**.

### Adicionado

- **Cifra em repouso** com Fernet (`PDL_DATA_ENCRYPTION_KEY`): segredo TOTP, códigos de
  recuperação 2FA (HMAC-SHA256 + Fernet) e pacotes LGPD no disco. Produção recusa chave
  vazia ou inválida; o configurador gera a chave sem rotacioná-la junto com `SECRET_KEY`.
- **Códigos de recuperação** na ativação do 2FA: dez códigos `XXXX-XXXX` aparecem uma vez
  na confirmação, valem no lugar do autenticador (login, painel e admin) e são consumidos
  na primeira utilização.
- Na página **Coming Soon**, o Entrar some a interface, troca o fundo estático pelo vídeo
  `videos/coming-soon/video.mp4` (sem áudio) e só então abre o login. Pular ou Esc interrompem; com
  menos movimento no sistema, o vídeo é ignorado.
- **Dumps PostgreSQL cifrados** (`./setup.sh backup`): AES-256-CBC via openssl quando
  `BACKUP_ENCRYPTION_KEY` está definida; produção exige a chave. A restauração aceita
  `.dump.enc` ou `.dump`.
- **TLS opcional no MySQL do Lineage** (`LINEAGE_DB_SSL`): o padrão continua sem SSL;
  `true` cifra o canal. Guia em [TLS no MySQL do Lineage 2](../integracoes/lineage-mysql-ssl.md).

### Alterado

- Logs de webhook de pagamento guardam só identificadores e status, sem PII nem
  `client_secret`. Pedidos encerrados perdem `client_secret` e códigos PIX/boleto.
- O configurador de produção preenche `PDL_DATA_ENCRYPTION_KEY` e `BACKUP_ENCRYPTION_KEY`
  se estiverem ausentes ou fracas, sem reescrever chaves já fortes ao rotacionar a
  `SECRET_KEY`.
- O índice `/panel` passa a ser o hall da conta: arte, retratos, saldo, bag, logins L2
  e proteção, além do progresso e das conquistas.
- `/panel/profile` coloca identidade, recado e números da jornada sobre a capa, com
  atalho para segurança.
- `/panel/shop` vira o mercado do painel: hall com arte própria, vitrine animada,
  carrinho e tokens `--theme-art-shop-*` remapeáveis pelo tema. No cartão, a arte
  fica só no banner; ícone, texto e botão seguem lado a lado. O histórico vira
  recibos com selo e total; o clique abre o detalhe da compra.

### Corrigido

- Em Painel e servidor, título, data e subtítulo do lançamento passam a
  compartilhar a mesma grade: rótulos e campos alinhados, sem o vazio ao lado
  da dica do título.
- A página **Coming Soon** passa a exibir slogan, descrição, crônica, rates e
  encantamento salvos em Painel e servidor: uma coluna só com as infos e outra
  com o hero original (título, contagem e botões). Personagens em pose de batalha
  (`images/coming-soon/`) flanqueiam os painéis, olhando para o visitante. Com a
  data vencida, o fundo vira o exército entrando no castelo e a party avança em
  pose de assalto.
- A ativação do 2FA em Conta e segurança mostra o QR Code do autenticador (PNG da URI
  `otpauth`) além da chave manual.
- A instalação pela Release deixa de abortar em `REDIS_PASSWORD is required`: o
  configurador grava a senha do Redis no `.env` antes de qualquer `docker compose`
  (`ps` / `up -d db`), porque o Compose interpola o YAML inteiro.

## [2.5.1] - 2026-09-17

Correções de concorrência, CSP, sessão JWT, OpenAPI e carga da vitrine de
lojas, a partir da avaliação de segurança de
[Victor Mendonça (@mend3)](https://github.com/mend3).

### Corrigido

- Compra (e cancelamento) de personagem no marketplace deixa de aceitar venda
  dupla sob requisições concorrentes: a transição `for_sale` → `sold`/`cancelled`
  é compare-and-set e ocorre antes do débito/crédito e da transferência no
  jogo. O perdedor da corrida não tem a carteira debitada. Achado relatado por
  [Victor Mendonça (@mend3)](https://github.com/mend3). A transferência no
  Lineage passa a exigir a conta de origem (`from_account`); zero linhas
  abortam e revertem o atomic do painel.
- Lance de leilão e fechamento de oferta vencida usam compare-and-set no preço
  atual e no status `open` → `finished` antes de movimentar carteira ou item.
- Resgates de bônus diário, passe e caça do dia gravam o comprovante único
  antes de creditar; conflito de unicidade vira “já resgatado”, sem segunda
  entrega.
- `script-src` da API e da SPA deixa de incluir `'unsafe-inline'`. O texto do
  carregamento inicial da SPA passou para `/bootstrap-language.js`. Admin,
  schema e Swagger/ReDoc conservam a política HTML. Relatado por
  [Victor Mendonça (@mend3)](https://github.com/mend3).
- Cookie `PDL-auth` passa a expirar com o JWT de acesso (15 minutos por
  padrão); `PDL-refresh` permanece com a vida do refresh. Relatado por
  [Victor Mendonça (@mend3)](https://github.com/mend3).
- `?limit=` inválido no ranking público deixa de responder 500: o valor vira
  10 e o teto continua 50. Relatado por
  [Victor Mendonça (@mend3)](https://github.com/mend3).

### Alterado

- Produção força `OPENAPI_DOCS_PUBLIC=false`, mesmo se a variável de ambiente
  estiver ligada. Relatado por
  [Victor Mendonça (@mend3)](https://github.com/mend3).
- A vitrine `/stores` espera 300 ms após a última tecla antes de consultar a
  API, reutiliza o resultado anterior enquanto busca e o gateway Lineage
  memoriza as lojas por 30 segundos. Relatado por
  [Victor Mendonça (@mend3)](https://github.com/mend3).

## [2.5.0] - 2026-09-17

Alterações desde **13 de setembro de 2026** (após `[2.4.0]`), consolidadas pelo histórico
Git até **17 de setembro de 2026**.

### Adicionado

- **Chefe da Arena das Feras:** ao chegar em +10 a arma permanece e destrava a
  **Queen Ant**. O duelo é luta de HP no servidor: cada **Golpear** (ou Espaço)
  resolve dano e crítico, o chefe responde se ainda estiver de pé, e a luta
  pode acabar antes. Só a vitória entrega 250k Adena, abre o modal da corrida
  (arma +10, fragmentos, críticos, dano e prêmio) e zera encante e fragmentos.
  Encantar no máximo fica bloqueado até essa luta.

- **Configurador da loja** em `/panel/admin/shop`: itens avulsos, pacotes e
  **Preencher catálogo low grade** com stacks Interlude NG/D/C (Adena,
  soulshot, poções, SoE/SoR, crystal/gemstone, encantes D–C) e pacotes de
  iniciante, mago, farm, PvP, encante, C-Grade, semanal e premium. Idempotente:
  não sobrescreve preço, nome ou pacotes já definidos.
- **Passe de batalha low rate** em `/panel/admin/rewards`: **Preencher passe
  low rate** (e `POST /api/v1/staff/games/autoconfig/` com `battle_pass`) cria
  30 níveis livres e premium, missões, trocas e marcos com stacks Interlude
  NG/D/C. Reaproveita a temporada semente, é idempotente e não apaga
  customizações.
- **Moderação da equipe** em `/panel/admin/moderation`: lista personagens
  (nick, conta L2, e-mail, online) e aplica kick, prisão/soltar, ban/desban e
  teleporte para vila, com motivo e histórico. As escritas vão ao SQL do
  dialeto Lineage; personagem online só reflete posição e kick no próximo
  login, e o banimento da conta impede o relogin.
- **Taverna da ficha:** teleporte para vila do catálogo Interlude, troca de
  cabelo/cor/rosto e limpeza de karma/PK no personagem offline, com preço no
  admin de serviços. UNSTUCK segue gratuito em Giran; TELEPORT reusa o mesmo
  UPDATE. Os novos serviços só aparecem quando o dialeto SQL e o preço ativo
  existem.
- **Caça do dia** em `/panel/rewards?tab=hunt`: missões sobre PvP, PK, tempo
  online e nível lidos no personagem L2, com snapshot por período e um resgate
  por missão. Staff edita `hunt-quests` na oficina de recompensas (PT/EN/ES).
- **Vitrine de lojas** em `/stores`: private stores offline somente leitura,
  busca por item/vendedor/vila e filtro por tipo, com retrato Interlude
  (homem e mulher de cada raça) e coordenadas XYZ para ir comprar. Recurso
  `game-stores`; some do menu quando o catálogo SQL não publica as consultas.
  Schema sem as tabelas de offline trade devolve a página como indisponível,
  sem 500. O mesmo retrato (raça × sexo) aparece em ficha, contas, rankings,
  marketplace, leilão, caça, inventário, troca Adena e moderação da equipe.
- Biblioteca compartilhada de ícones esmaltados em
  `frontend/src/components/icons`: pacote, carrinho, troca Adena, escudo
  conferido e estandarte, no mesmo desenho das conquistas. O kit (`Glyph`,
  tons e faíscas) também passa a alimentar as artes das conquistas.

- CRUD de **calendário**, **FAQ**, **wiki**, **downloads** e **avisos** na central
  da staff (`/panel/admin/calendar`, `/panel/admin/faq`, `/panel/admin/wiki`,
  `/panel/admin/downloads`, `/panel/admin/notifications`): listar, criar, editar
  e excluir sem sair do painel. Avisos vão a um usuário ativo ou a todas as
  contas ativas, com entrega por Web Push.
- Extensões de cliente passam a **embarcar SQL Lineage** em
  `extensions/<cliente>/infrastructure/lineage/queries/`: overlay do dialeto do
  core (mesmo `-- name:` substitui) ou dialeto completo, sem patch em `apps/`.
  Hash de senha nova configurável (`LINEAGE_PASSWORD_ALGO`). Overlay pode
  declarar `manifest.json` com `core_revision` (`LineageQueryCatalog.CONTRACT_REVISION`).
  A SPA descobre módulos pela pasta (`*/index.tsx`), i18n em `ext.<id>`, itens
  `nav`, encaixes `slots` (`panel.dashboard`, `character.aside`, `admin.hub`) e
  `extensionApi()` via `services/api.ts`.
- Extensões se encaixam em fluxos do core sem fork: `IHookBus` publica
  `checkout.completed`, `payment.settled` e `account.linked` após o UnitOfWork;
  `IPaymentGatewayRegistry.register` troca/acrescenta gateway; `IMailer` continua
  via DI; recursos `ext.<id>.<slug>` entram no Controle de recursos
  (`declare_extension_resource`) e a SPA aplica `ResourceGate` + filtro de menu.
  Gettext das extensões entra em `LOCALE_PATHS` (Jazzmin e API).
- Instaladores das versões publicadas para Linux (`packaging/install.sh`) e
  Windows (`packaging/install.ps1`): baixam o ZIP da GitHub Release, configuram
  o `.env` e sobem o Compose **puxando** imagens do GHCR, sem build no servidor.
- Workflow **Release publicada**: suíte, imagens `backend`/`web` no GHCR, ZIP
  `pdl-pro-X.Y.Z.zip` com checksum e anexos `install.sh` / `install.ps1`.
- `./setup.sh pack-release` e `scripts/pdl_release.py` para gerar o pacote
  localmente; Compose de produção interpola `PDL_BACKEND_IMAGE` e `PDL_WEB_IMAGE`.
- Guia [Distribuição](../operacao/distribuicao.md).
- Armazenamento privado (`PRIVATE_MEDIA_ROOT`, volume `private_files`) para o pacote de
  portabilidade LGPD: o arquivo sai apenas pela view com token assinado, tem nome com sufixo
  aleatório e não é publicado em `/media/`.
- Recusa de inicialização em produção quando a `SECRET_KEY` está vazia, contém marcador de
  exemplo (`django-insecure`, `change-me`) ou tem menos de 50 caracteres.
- Senha obrigatória no Redis de produção (`--requirepass`, `REDIS_URL` com credencial),
  gerada pelo configurador (`--rotate-redis-password`) e exigida pelo `deploy.sh`.
- Saneamento compartilhado de imagens enviadas (`common/images.py`): PNG/JPEG/WebP estáticos,
  até 2 MB e 1024 × 1024, reescritos como PNG sem metadados. Aplica-se a avatar, ícone de item
  customizado e imagem de apoiador.
- Ilustrações próprias para as conquistas do painel e do perfil, no mesmo desenho das
  atividades do Denkynho: 35 artes vetoriais cobrindo login, loja, leilão, carteira, baús,
  minigames, pescaria, Battle Pass, marketplace e progressão, resolvidas pelo código da
  conquista com reserva para códigos de extensões de cliente.

### Alterado

- Lutar na **Arena das Feras** fica vermelho quando a fera não pode ser
  combatida (arma fraca ou respawn), com o cursor de proibido no hover, e
  amarelo sem fichas. No +10 as feras comuns ficam com Lutar cinza e
  bloqueado; só a Queen Ant aceita combate.
- Encantar na **Arena das Feras** para no +10: a arma não zera mais nesse
  passo e o prêmio de 250k Adena passa a sair só da vitória contra o chefe.
- Combate da **Arena das Feras** compara encante e requerimento: arma acima
  do pedido da fera vence sempre; no mesmo encante a vitória fica entre
  cerca de 74% e 92% (a luta gasta ficha). O chefe (Queen Ant no +10) é luta
  de HP com crítico: a ficha cai ao iniciar, cada Golpear é uma rodada no
  servidor, e o chefe responde se sobreviver. A vitória abre um
  modal com fogos, arma +10, fragmentos da corrida, críticos, dano e 250k Adena, e zera
  arma e fragmentos.
- A **pescaria** em `/panel/games?tab=fishing` deixa de misturar escolha e
  compra no mesmo clique: o quadro põe a isca na linha, **Obter** reposição
  fica visível (nome, bônus e custo, sem hover) e um «?» explica vara, iscas
  e coleção. A barra de XP mostra o progresso até o próximo nível. O cais
  divide iscas e lançar em dois painéis com borda (quantidade em cima,
  três células de isca e o poço de lançar). O palco anima a vara do nível
  (junco → divina, `rod-1.webp`–`rod-10.webp`) e pinta boia, linha e ritmo
  conforme a isca (comum, aprendiz ou encantada).
- No caça-níquel da Mesa da Taverna, os nomes sob os cilindros giram com a
  fita e só param no resultado quando o giro acaba. Os cinco símbolos
  (espada, escudo, coroa, Adena e pergaminho) passam ao desenho esmaltado
  das conquistas.
- O **controle de recursos** em `/panel/admin/resources` passa ao chrome de
  Jogos/Serviços: cartões por categoria, código do módulo, interruptor
  compartilhado e nomes atuais (**Pescaria**, **Caça do dia**, **Lojas do
  jogo**, **Nível e conquistas**), com i18n pt/en/es. A lista pública da API
  deixa o rótulo legado «Pesca»/«Progresso».
- Notícias, calendário e roadmap passam a editar e servir PT/EN/ES: a staff
  grava `*_en`/`*_es` em `/panel/admin/news`, `/panel/admin/calendar` e
  `/panel/admin/roadmap`; o site público pede `?lang=` (home, news, calendário
  e roadmap). Eventos do calendário ganham colunas de tradução no banco.
- A central de avisos deixa o menu e a rota `/panel/notifications`: o sino
  fica na barra superior do painel, com lista, leitura e push no painel
  flutuante. URLs antigas (`/panel/notifications`, `/painel/notifications`,
  `/notifications`) levam ao Painel.
- Atendimento sai do menu do painel. O jogador abre `/panel/support` só pela
  Ajuda (`Atendimento da equipe` ou chamado contextual). Chamados à espera do
  jogador passam a marcar o item Ajuda.
- A tela dedicada `/panel/progress` sai do produto: nível, XP, conquistas e
  prêmios de evolução da conta passam a viver no Painel (`/panel`). URLs
  antigas (`/panel/progress`, `/painel/progress`, `/progress`) redirecionam
  para o dashboard. Passe, bônus diário e 2FA permanecem em Jornada e
  recompensas e em Conta e segurança.
- A jornada de recompensas do painel passa a usar o mesmo chrome de Jogos,
  Progresso e Carteira: hero com arte do tema, selo de nível, calendário com
  carimbo do dia e pódio no ranking. A **Caça do dia** acompanha as missões do
  passe (selo do personagem, snapshot PvP/PK/tempo, barras de progresso e
  seletor no tema).
- O programa de apoiadores ganha o mesmo chrome: hero com arte, saldo de
  comissão em evidência, fichas de cadastro e estados vazios com ícone.
- `./setup.sh deploy --production` deixa de reconstruir imagens quando o `.env`
  aponta para uma imagem publicada; nesse caso o padrão é `--pull`.
- Pacote de release e clone sem `docker-compose.yml` de desenvolvimento passam
  a ser aceitos pelo `setup.sh` (árvore só com `docker-compose.prod.yml`).
- Senha de conta do jogo passa a exigir oito caracteres no cadastro e na troca (antes seis),
  na API e nos formulários do painel.
- Nginx de desenvolvimento e produção enviam CSP, `X-Frame-Options`, `Referrer-Policy` e
  `X-Content-Type-Options` em `/static/` e `/media/`, negam `/media/lgpd_exports/` e só
  aceitam `X-Forwarded-For` de proxies internos para a chave do rate limit.
- O segredo TOTP deixa de aparecer no admin do usuário; desmarcar a autenticação em dois
  fatores apaga o segredo e obriga novo cadastro.
- Conquista bloqueada passa a mostrar a própria arte como silhueta esmaecida com cadeado
  sobreposto, borda tracejada e rótulo de estado em destaque, no lugar do cadeado genérico.
- A vitrine de lojas em `/stores` pinta cada cartão pelo tipo: ouro na venda,
  azul na compra, violeta no pacote e verde no craft (borda, selo, preço e
  retrato). Pacotes de tema podem remapear `--theme-store-sell|buy|package|craft`.
  Receitas mostram o ícone do item produzido ao lado do pergaminho.
- Ícones decorativos pintados com `--gold` (pacotes e carrinho da loja, hero e
  resumo da troca Adena, estandarte do roadmap e recompensa sem item) passam a
  usar ilustrações esmaltadas em `frontend/src/components/icons`, no mesmo
  desenho das conquistas.

### Corrigido

- A home deixava de montar no Vite no Windows: o import de `CharacterAvatar`
  resolvia para o helper `.ts` (Vite tenta `.ts` antes de `.tsx`) e a SPA
  ficava no “Preparando sua jornada”. O componente passa a ter um barrel
  `.ts` que reexporta o retrato.
- No cantinho do Denkynho em telas estreitas, a dica do dia passa a ter a
  mesma largura e a mesma altura da faixa da pergunta.
- Webhook de pagamento com `order_id` de um pedido e `external_id` de outro passa a ser
  recusado e registrado em log, em vez de liquidar o pedido indicado nos metadados.
- As quatro abas da jornada (passe, bônus diário, caça do dia e rankings)
  voltam a caber numa linha no desktop; a grade ainda era de três colunas.
- Ícone Jazzmin do duelo do chefe (`games.economybossduel`) e typecheck da SPA
  (`Timeout` do golpe da Queen Ant e arquivos `.test.tsx` fora do tsconfig da
  aplicação).

## [2.4.0] - 2026-09-13

Alterações desde **10 de setembro de 2026** (após `[2.3.0]`), consolidadas pelo histórico
Git até **13 de setembro de 2026**.

### Adicionado

- Palco de combate na **Arena das Feras**: golpes, barras e retrato da fera
  no palco; vitória ou derrota só depois da animação, sem toast.
- Confirmação de pagamento **mock só no admin** (`POST /api/v1/staff/payments/{id}/confirm-mock/`
  e botão em `/panel/admin/reports/financial/payments`), com aviso vermelho piscando
  de que o crédito não é um pagamento real. O jogador cria o pedido simulado e
  não consegue confirmar nem processar sozinho, mesmo com `PAYMENT_MOCK_AUTO_CONFIRM`.
- Self-service LGPD em `/panel/security`: exportação de dados por e-mail,
  exclusão/anonimização com OTP, preferências de cookies e enforcement real
  (analytics → Sentry; funcionais → persistência de idioma).
- Aviso explícito de **sessão expirada** (toast + lead no login) quando o refresh
  JWT falha de forma definitiva; logout manual não dispara a mensagem.
- Ficha do personagem (`/panel/accounts/...`): paperdoll no estilo do inventário
  L2 (slots, silhuetas SVG, modal de item), grade de **inventário** e **warehouse**
  (baú) com localização dos itens, e extras de ficha (Adena, karma, tempo online,
  último acesso, clã/ally com crest).
- **Leilão de personagem** em `/panel/auctions` (`kind: item | character`): criação
  com custódia na conta master, lances sem inventário de destino, fechamento
  automático no vencimento (transferência ao vencedor ou devolução ao vendedor),
  guards de offline/propriedade/listagem duplicada vs marketplace, e UI/i18n
  pt/en/es.
- Snapshot de **bag_items** e **skills** no leilão de personagem (inventário,
  warehouse e janela de skills no momento da publicação); o detalhe reutiliza
  paperdoll, bag/baú e skills da ficha.
- Arte original dos minigames no tema default (`images/games/*`) e palcos
  animados em `/panel/games` (roleta, baús por raridade, dados/slots, lago e
  arena), remapeáveis por `--theme-art-games-*`.
- Autoconfiguração dos minigames em `/panel/admin/games` (**Configurar todos**
  e o **configurador** por jogo): `POST /api/v1/staff/games/autoconfig/` cria
  um catálogo Interlude low rate com stacks (Adena, soulshots, poções,
  scrolls e encantamentos) e a tela permite editar parâmetros, prêmios,
  peixes, monstros e itens de baú pelo catálogo de itens.
- Pacote instalável de ícones de skills (`frontend/assets/skill-icons.tar.gz`):
  os PNGs entram em `frontend/public/skill-icons/` como `/skill-icons/<ID>.png`,
  fora do Git; `predev`/`prebuild` restauram o pacote. Ver
  [Ícones de itens e skills](../integracoes/icones.md).
- Lista de **skills do personagem** na ficha (`/panel/accounts/...`): janela no
  estilo do cliente L2 (abas Active/Passive e pastas Physical, Magic,
  Reinforcement, Weaken, Clan/Hero), com ícones, nível, encanto (+0…+N
  decodificado do `skill_level`) e nomes do XML; `GET
  /api/v1/customer/server/characters/<id>/skills/`.

### Alterado

- Na central de jogos, o saldo de fichas do hero atualiza na hora em
  que a jogada gasta ou credita fichas (roleta, baú, taverna, pesca e
  arena), sem precisar recarregar a página.
- A **Arena das Feras** divide o card em duas colunas: lista de feras,
  forja e palco só para o combate.   O encante atual fica no cabeçalho
  ao lado da trilha (+1 a +10).   Encantar abre um modal da tentativa
  e só então mostra vitória ou derrota (explosão dourada, cinzas na
  falha e celebração extra no +10), sem toast. A arma ganha sprite
  própria de +0 a +10 (luz de encante no estilo Lineage). A arena
  tem dez oponentes, cada um com retrato próprio. A forja
  mostra fragmentos e o botão. Lutar fica
  desativado (com relógio circular) enquanto a fera não pode combater,
  amarelo sem fichas, e Encantar fica verde com 10 fragmentos.
  No celular o palco sobe para a animação ficar visível.
- Na **Pescaria**, vara, lançar e troca de iscas ficam no mesmo painel;
  a moldura da isca em uso fica marcada, e trocar já deixa essa isca
  pronta para o lançamento. Nome, custo e dica só aparecem ao apontar
  o mouse.
- Na **Pescaria**, iscas e peixes passam a ter nome/descrição em pt, en e es
  (campos `*_en` / `*_es`, editáveis no admin). A API devolve o texto do idioma
  ativo; sem tradução, cai no português.
- Na **Pescaria**, o lançamento gasta 1 isca (comum ou encantada), não fichas.
  Fichas só compram isca comum (**1 ficha = 10**). As duas encantadas saem
  das comuns: aprendiz por 3 e encantada por 8.
- A **Pescaria** ganhou sprites em pixel art das espécies (lambari, dourado,
  piraíba e pirarucu), cardume com esteiras no lago, sequências de lançamento
  e fisgada, e o salto ou a fuga do peixe no palco e na coleção, com bolhas,
  splash, spray e o peixe no centro do lago, que some em seguida. O layout passou
  a um módulo único (lago + HUD, loja ao lado, coleção em grade), sem o vazio
  entre cards e sem timestamp ISO nos lances. O lago agora tem doze espécies,
  inclusive Koi Etéreo, Boiúna e Serafim de Eva (raridade divina). A coleção
  lista as espécies em duas colunas de raridade (comum/raro e
  épico/lendário/divino).
- Na **Roda da Fortuna**, o giro fica no centro vertical do card. O fundo da
  coluna anima com faixas e partículas; a roda deixa de ter o halo oval que
  vazava do círculo. A lista de prêmios usa a barra de rolagem do tema. O card
  do bônus diário ganhou o passo a passo e dicas.
- Prêmios dos minigames no estilo **Interlude low rate**: roleta, baús e
  pescaria entregam stacks (Adena 50k–5M, soulshots, poções, scrolls e
  encantamentos D–B); a arena no +10 rende 250k Adena. A lista em
  `/panel/games` mostra a quantidade; o autoconfig desativa o catálogo antigo
  de unidade isolada.
- Roda da Fortuna em `/panel/games`: tambor circular que mostra poucos itens
  por vez; o pedido vai à API na hora, o giro começa rápido e desacelera, e
  o palco só revela o prêmio (pop + fogos, sem toast) depois de 5s; a derrota
  pinta o círculo em vermelho, treme e marca o X.
- Baús Encantados em `/panel/games`: o título da aba tem um “?” que abre
  o passo a passo (mira, compra, abrir e resetar). Cada baú mostra o item
  em mira e o que mais pode sair; as aberturas deixam de se chamar
  boosters; a arte passa a
  ser pixel art da paleta do painel (sem foto de IA). A compra em reais
  sela o item em mira em um dos pacotes — quem abrir todos sempre leva; a
  sorte só decide se sai cedo ou no último. Abrir um pacote gasta 1 ficha:
  o baú do card treme e um modal no centro anima frames reais (fechado,
  entreaberto e aberto) por raridade, com fogos e o item, sem toast. O
  autoconfig separa o catálogo por raridade e inclui Ring of Baium no baú
  lendário. Os baús selados (ativos) usam um fundo mais marcado que os da
  loja, com o botão de abrir em verde; os CTAs ficam no rodapé do card,
  centralizados.   Quando o item em mira já saiu, uma faixa vermelha cruza
  a arte do baú. O autoconfig passa a selar 20–50 pacotes por
  baú (comum 20, raro 30, épico 40, lendário 50). O item em mira é
  sempre lendário e muda por baú (Blessed A / Armor S / Weapon S / Baium),
  com o resto do catálogo em stacks low rate. O reveal da mira troca o fundo
  do modal para um lavado dourado-violeta, com partículas e faixas em
  movimento, distinto do ouro dos outros pacotes. Resetar exige ter
  aberto um pacote e pede confirmação.
- Mesa da Taverna em `/panel/games`: cubo de dado 3D no feltro (seis
  faces, tombo até a face sorteada de frente, com brilho de escolha
  e volta ao repouso em alguns segundos), gabinete de caça-níquel
  com SVGs dos símbolos, giro fluido em sequência e, no resultado,
  modal de vidro limpo (mesa escurecida, lavado e anel) em ouro ou
  alerta, sem toast. Ícone com nome (Espada, Escudo, Coroa…) e, na
  colunas de jogo, as regras do dado (par/ímpar/alto/baixo · 2×) e
  do giro (10× / 2× / nada).
- Detalhe do marketplace (`/panel/marketplace`): paperdoll, bag/warehouse e
  skills no mesmo visual da ficha; o anúncio grava o snapshot na publicação
  para o comprador ver o personagem em custódia.
- Grades de inventário/warehouse e de skills na ficha: o mesmo quadrado
  (`48px`, ícone `32px`) nas duas janelas.
- `start-dev.bat` ficou seletivo: pip só em venv novo ou `requirements.txt`
  diferente, `npm install` só se o lock mudou, e não abre outra janela se
  API (`8000`) ou Vite (`3000`) já respondem. `PDL_FORCE_PIP=1` força o sync.
- Sem fichas nos jogos (`/panel/games`), a recusa abre um modal de vitrine
  (pacotes, total em reais e medalhão dourado) para comprar com o saldo da
  carteira, em vez de só o toast de saldo insuficiente.

### Corrigido

- No reveal dos **Baús Encantados**, o item volta a ficar centralizado sob o
  baú: o pop da roleta (`translate(-50%, -50%)`) não se aplica mais ao prêmio
  do modal, que já está no fluxo.
- Paperdoll da ficha (`Itens equipados`) voltou a ficar centralizado na coluna.
- Chrome visual das áreas legais e cookies alinhado ao tema público (ouro/marrom,
  `public-pages.css` + `terms.css` remapeável no público e no painel), no lugar
  do CSS genérico empacotado no Vite.

## [2.3.0] - 2026-09-10

Alterações desde **9 de setembro de 2026** (após `[2.2.0]`), consolidadas pelo histórico
Git até **10 de setembro de 2026**.

### Adicionado

- Pacote legal completo (Termos, Privacidade, Acordo, Cookies, LGPD) em pt/en/es,
  histórico público `/legal/history`, banner de cookies versionado e reaceitação
  obrigatória no painel quando `LEGAL_DOCS_VERSION` muda; identidade do
  controlador configurável por env. Ver
  [Documentos legais e LGPD](../funcionalidades/documentos-legais-e-lgpd.md).
- Atalhos **API** e **Painel** no header do Django Admin/Jazzmin (ao lado de
  Componentes), espelhando a topbar da documentação OpenAPI.
- Card **API** no hub `/panel/admin` (módulo Sistema), com link externo para
  `/api/docs/swagger-ui/` e textos pt/en/es.
- Área e guia de **extensões de cliente** (`backend/extensions/`,
  `frontend/src/extensions/` com catálogo + `VITE_PDL_EXTENSIONS` e montagem
  em `AppRoutes`, `PDL_EXTENSION_APPS`, `extensions.surface` e skeletons
  `_example`) para overlay sem patchar o core; ver
  [Extensões de cliente](../arquitetura/extensoes.md).
- Django **gettext** no backend: `LANGUAGES` pt-br/en/es, `LocaleMiddleware`,
  `ApiLanguageMiddleware`, catálogos em `backend/locale/`, `POST /i18n/setlang/`
  e tradução das mensagens base de `DomainError` na borda HTTP; a SPA envia
  `X-Language` e `Accept-Language`.
- Cobertura gettext ampla do admin/Jazzmin: `verbose_name` / choices / help_text
  dos modelos, `AppConfig`, fieldsets, formulários, e-mails de conta/vinculação,
  `welcome_sign` do Jazzmin e catálogo de msgids de domínio (~300 strings EN/ES).
- Mensagens de **API** (auth, validators, serializers, staff e envelope de erro)
  com gettext; o exception handler também traduz `message`/`details` no idioma ativo.
- Correção dos catálogos EN/ES: remoção de restos *fuzzy* (`#|`) que mapeavam
  msgids parecidos para `msgstr` errados (ex.: refresh ausente, ID de item, 2FA).
- Internacionalização **pt/en/es** das telas admin da SPA (`admin.json`: chrome,
  finanças, server, themes, commerce, custom items, item watch, game content,
  roadmap, supporters e demais módulos).
- Summaries/descriptions OpenAPI e tags do Spectacular com `gettext_lazy`,
  catálogos EN/ES preenchidos.
- Fechamento das lacunas de chrome i18n: Pesca (`FishingGame`), labels de
  `ProgramUI`, fallbacks HTTP/OAuth/pagamentos/`ItemIdField`, templates Jazzmin
  (`base.html` / `pdl_components.html`) e formatadores sem `pt-BR` fixo nas telas
  do painel.

### Alterado

- Dependências Python: `bleach` 6.4.0 (XSS/URI), `djangorestframework` 3.18.1,
  `mercadopago` 3.6.0, `psycopg2-binary` 2.9.13, `sentry-sdk` 2.69.1; `pip-audit`
  limpo. Django permanece em 6.0.8 (`django-celery-beat` <6.1).
- Tema builtin renomeado para **PDL Classic**, com descrição voltada à identidade
  visual (Aden, tipografia e look original), em vez de “PDL Default / tema preservado”.

### Corrigido

- Edge Nginx (dev e produção) passa a encaminhar `/i18n/` ao Django; sem isso o
  `POST /i18n/setlang/` do seletor de idioma caía no estático da SPA e respondia
  **405 Not Allowed**.
- Idioma da SPA e da API sincronizados: o cliente envia `X-Language` e, nas
  rotas `/api/`, `Accept-Language` prevalece sobre o cookie `django_language`
  (antes o setlang do Jazzmin travava o gettext da API no idioma do admin).
- Seletor de idioma no **admin** (Jazzmin + login) e na documentação **Swagger/ReDoc**,
  com sync bidirecional cookie `django_language` ↔ `localStorage` `pdl.language`.
- Migrações pendentes de `Meta.verbose_name` (gettext) em `games`, `programs`,
  `server` e `shop` — `makemigrations --check` volta a passar.
- Tela **Coming Soon** / abertura do servidor passa a usar i18n pt/en/es (kicker,
  subtítulo de abertura, contagem e CTAs), em vez de textos fixos em português, e
  inclui seletor de idioma (a página substitui o layout público sem nav/footer).
- **Landing** (`HomePage` default): copy da UI em pt/en/es; o hero do tema builtin
  usa o marketing traduzível (não o nome/descrição técnicos do pacote).
- Páginas públicas **Info**, **Rankings**, **Wiki**, **News**, **Roadmap** e
  **Legal** (acordo/termos/privacidade) com chrome i18n pt/en/es; wiki/news/legal
  pedem `?lang=` conforme o idioma ativo.
- Cobertura i18n restante do público: **Downloads**, **Calendário**, **FAQ**
  (`public.json`), fluxo de **auth** (`auth.json`), chrome do tema **portal-v1**
  e mensagem do **ResourceGate**.

## [2.2.0] - 2026-09-09

Alterações desde **2 de setembro de 2026** (após `[2.1.0]`), consolidadas pelo histórico
Git até **9 de setembro de 2026**.

### Adicionado

- Área unificada de **Relatórios** na staff (`/panel/admin/reports`) com categorias
  Financeiro, Inventário, Leilões, Compras da loja e Marketplace; APIs em
  `/api/v1/staff/operational-reports/`.
- Internacionalização **pt / en / es** na SPA (`i18next`), seletor de idioma persistente,
  campos `*_es` (e EN onde faltava) em FAQ, notícias, wiki, roadmap e documentos legais;
  assistente e FAQ aceitam `lang=es`.
- Cobertura pt/en/es das telas de engajamento do painel (Jogos, Jornada e recompensas,
  Progresso, Apoiadores e Ficha do personagem) e da área administrativa (central de
  módulos, relatórios operacionais e financeiros, fila de chamados), com novos blocos
  `games`, `rewards`, `progress`, `supporters` e `character` em `panel` e `support`,
  `statusLabels` e `finance` em `admin`.
- Observabilidade: logging estruturado, auditoria, integração Sentry e middleware de
  rastreamento de requisições e erros.
- Central de **Help** com FAQ (categorias, busca, audiência, suporte EN), artigos só
  para o assistente e tipagens diárias contextuais com múltiplas dicas por tópico.
- Companheiro **Denkynho**: personalidade local, preferências (nome preferido, detalhe
  da resposta), handbook administrativo, emoções/empatia, moderação, protocolos de
  segurança (crise, assédio, injeção de prompt) e respostas sociais.
- Integração de modelo de IA local e remoto para o assistente (Docker, variáveis de
  ambiente, fallback e validação de endpoint).
- Cuidados e vida do mascote: ações (carinho, banho, caminhada, dança etc.), rotina
  ambiente, poses/overlays PNG, cenas de guarda-roupa (jardim, biblioteca, acampamento,
  lago) e ícones de atividade.
- Página **Coming Soon** com título/subtítulo/data de lançamento, countdown, efeitos
  visuais, restrição de login para não-staff e coexistência da landing em `/home`.
- Gestão de sessões ativas: listar, revogar uma sessão e revogar as demais.
- Conclusão de credenciais para usuários OAuth (`CompleteCredentialsUseCase`).
- Promoções de compra de moedas (`CoinPurchasePromo`) no catálogo de pagamento e
  gestão/exibição na carteira.
- Validação de contas de jogo, limpeza de contas órfãs e reforço no acesso a
  personagens.
- Paginação de pedidos de pagamento e transações da carteira, com `created_at` /
  `paid_at` nas respostas.
- Configuração de layout de temas (ordem e visibilidade de seções) e exibição do
  contrato de compatibilidade na instalação de temas.
- Configuração administrativa de MFA; rate limits dedicados de login/cadastro;
  request key em operações de serviço de personagem.
- Componente `Select` temático compartilhado nos formulários; emblema `PDLSymbol` e
  arte original na home (trailer, seções visuais).
- Sanitização HTML em descrições de roadmap e notícias.
- Migração documentada de **Clean Architecture + DI** no backend e de **camadas SPA**
  no frontend (PDFs e guias em `docs/arquitetura/`); regras espelhadas em `AGENTS.md`.
- Cobertura de temas no caminho público/painel: `data-theme-surface` consistente,
  Coming Soon no chrome do tema, CSS de features em tokens `--theme-*` / `--panel-*`.

### Alterado

- Backend alinhado a portas, casos de uso e `AppProvider`: conquistas, progresso,
  OAuth, WebAuthn, e-mail, recompensas de jogos e sessão de autenticação
  (`IAuthSessionService.require_user`; cookies JWT montados na presentation).
- Frontend: barrel `services/api.ts`, serviços por capacidade (`gamesApi`,
  `programsApi`, `staffGameContentApi`, `catalogApi`), páginas finas e invalidação
  TanStack escopada; Help enxuto via controller de feature.
- Exceções de domínio mais específicas em ações de jogo e concessão de recompensas;
  repositórios no lugar de acessos ORM espalhados nos fluxos de conta/perfil.
- Tokens de acesso/refresh removidos do corpo das respostas de autenticação
  (sessão por cookies).
- Limite de mensagem do chat do assistente elevado para 400 caracteres.
- Datas e números do painel e dos relatórios seguem o idioma ativo: os formatadores
  fixos em `pt-BR` deram lugar a `formatDate`, `formatDateTime` e `formatNumber` em
  `frontend/src/lib/formatters.ts`.
- Textos sociais do Denkynho (boas-vindas, intenções e “como estou”) passaram a
  `personality.json` (pt/en/es); matchers e poses permanecem no código.
- Estilos do painel admin e da Help refinados para hierarquia e responsividade com
  tokens de tema.
- Arquivos `.log` passam a residir apenas em `backend/log/` e `frontend/log/`
  (handler rotativo no Django de desenvolvimento; Vite espelha warn/error e proxy).
- URLs da SPA padronizadas em inglês (`/panel`, `/info`, `/home`, `/panel/help`,
  `/panel/admin/reports/...`); paths em português redirecionam para os equivalentes.
  Catálogo de telas do Denkynho, links de notificação de suporte e handbook alinhados.

### Corrigido

- O `requirements.txt` do backend passa a instalar PyTorch CPU. O wheel padrão do
  PyPI no Linux puxava CUDA 13 e esgotava o disco no `docker compose` de produção.
- Bloqueio de respostas em chamados fechados ou resolvidos, com mensagem clara.
- Layout, assets e responsividade da página Coming Soon (incluindo mobile).
- Caminhos e âncoras de assets/poses do Denkynho; pin de estrela e overlays ambiente.
- Documentação local de desenvolvimento (proxy com backend indisponível) e caminhos
  de teste no Vitest.
- Ícones Jazzmin dos models de programas e descrição OpenAPI da tag
  `Staff / Relatórios`.

## [2.1.0] - 2026-09-02

### Adicionado

- Sistema global de temas instaláveis por ZIP, com API pública do tema ativo e
  administração restrita a superusuários para instalar, ativar, restaurar e remover
  pacotes.
- Renderer declarativo `portal-v1`, com identidade visual aplicada à home, páginas
  públicas internas, autenticação, painel do jogador e administração React.
- Tema Valorem de referência, baseado no projeto `PDL/SITE`, com composição portada
  para React, menu móvel, countdown, cards de sistemas, rankings interativos, CTA,
  notícias, shells privados e assets próprios.
- Contrato estável de superfícies e componentes temáticos por meio de
  `data-theme-surface` e `data-theme-part`, abrangendo botões, cards, campos, abas,
  cabeçalhos e estados de consulta.
- Criação automática de `MEDIA_ROOT/themes` pelo deploy e pelo instalador, permitindo
  o primeiro uso com volume de mídia vazio.
- Gestão de contas pela equipe, com listagem e inspeção de usuários, visualização das
  contas e personagens vinculados, alteração de papéis e desvinculação controlada.
- Consulta detalhada de personagens e preços dos serviços de conta e personagem no
  painel do jogador.
- Autenticação por OAuth, proteção hCaptcha no cadastro e suporte a avatar no perfil.
- Inventário por conta e personagem, visualização de equipamentos, seleção de itens,
  regras de negociabilidade e gerenciamento de bolsas usado pelo inventário, jogos e
  checkout.
- Pacotes de carrinho, códigos promocionais e integração das compras com conquistas e
  recompensas de progresso.
- Datas de criação e atualização nos leilões, com informações adicionais na experiência
  de lances e listagem.
- Central de suporte para jogadores e staff, com abertura, resposta, atribuição e
  acompanhamento de chamados.
- Evolução do passe de batalha com missões, trocas e resgate automático de recompensas;
  melhorias no bônus diário, batalhas, pesca e conteúdo dos jogos.
- Observação da economia de itens na central da staff, com categorias, snapshots,
  favoritos, comparação e enriquecimento pelos metadados XML do Lineage.
- API pública de metadados de itens, catálogo customizado administrável e resolução
  compartilhada de nomes, ícones, tipos e regras de troca.
- Pacote de ícones de itens incorporado ao artefato de produção e scripts para importar,
  empacotar e reconstruir o catálogo do frontend.
- Scripts operacionais de instalação, configuração, deploy, backup e restauração,
  incluindo rotação de segredos e detecção do ambiente de produção.
- Stack de produção com Compose, Nginx, frontend estático, health checks e suporte a
  implantação atrás de proxy reverso externo.
- Biblioteca React de botões, campos, cards, cabeçalhos, abas, paginação e estados de
  consulta, com catálogo interativo para desenvolvimento.
- Base visual compartilhada no Django/Jazzmin, página de componentes administrativos e
  assets comuns para botões e ações nativas.
- Testes de autorização, identidade, pagamentos, carteira, inventário, comércio,
  infraestrutura e atendimento no backend; contratos HTTP, sessão, rotas e
  interações de telas no frontend. [Resultados e limites](2026-09-02-testes.md).
- Cobertura com pisos verificados, Testing Library/jsdom, checagem de tipos dos
  testes e workflow de qualidade para backend e frontend.
- Política obrigatória de testes para novas features e correções em `AGENTS.md`
  e no guia de desenvolvimento.
- Guias de testes, frontend, pagamentos, backup/restauração e diagnóstico, com
  documentação organizada por assunto em `docs/` e índice central.
- Relatórios financeiros na central administrativa: saldos, fluxo de caixa diário,
  pedidos e pagamentos, e reconciliação de carteiras, com filtros, totais, paginação
  e gráfico de movimentações. APIs restritas à equipe; bônus incluídos na reconciliação
  e totais de pagamentos separados por BRL/USD.
- Documentação de desenvolvimento, configuração, API e implantação.
- Guias de contribuição e segurança.

### Removido

- Rede social: feed, curtidas, comentários, amizades e chat entre jogadores.
- Módulo de clãs, incluindo perfis, endpoints e telas que ainda dependiam da
  implementação social removida.

### Corrigido

- Resolução dos assets declarados pelo tema instalado, precedência da folha de estilo
  do pacote e conflito entre a navegação global e o chrome do renderer Valorem.
- Responsividade das ações e formulários do shell de autenticação Valorem.
- Sessão por cookies, renovação de autenticação e preservação do estado do usuário
  entre carregamentos e respostas expiradas.
- Autorização de personagem na consulta de inventário e sinal de saídas no extrato.
- Limpeza da seleção ao trocar de conta no inventário e bloqueio de publicação
  duplicada de personagem no marketplace enquanto a requisição está pendente.
- Tratamento de falhas observáveis no marketplace e nos fluxos de conta, perfil,
  carteira, loja, inventário, jogos e suporte.
- Cotação por código de pacote, validação de identificador OAuth, desafios 2FA
  malformados e autenticação de contas desativadas entre as etapas.
- Conversão de transports e tratamento de falhas de verificação de passkeys.
- Consultas SQL do dialeto Dream v3 alinhadas ao schema real do Lineage.
- Caminho do SQLite resolvido corretamente nas configurações locais.
- Preservação do prefixo `/api` e normalização de caminhos ao operar atrás de proxy
  reverso, incluindo a seleção correta do Compose de produção.
- Disponibilidade dos ícones de itens depois do build e do deploy de produção.

### Alterado

- O tema `default` passou a funcionar como fallback interno, imutável e restaurável;
  pacotes e mídias de temas permanecem fora do Git e são persistidos no volume de
  mídia da instalação.
- HTML e comportamentos JavaScript específicos de temas passaram a ser executados por
  componentes React homologados. O ZIP aceita CSS, manifesto e assets locais, mas
  bloqueia HTML/JavaScript arbitrário e referências externas.
- A observação de itens deixou as telas isoladas do Django Admin e passou a integrar a
  central React da staff, preservando ferramentas administrativas especializadas.
- A exibição de personagens, equipamentos e itens negociáveis passou a compartilhar as
  mesmas regras e metadados do catálogo Lineage.
- O painel privado recebeu menu lateral recolhível, navegação reorganizada e comportamento
  responsivo para desktop e celular.
- Formulários de usuários no Django Admin passaram a usar seletores de grupos e permissões
  com busca e transferência; ícones do Jazzmin foram centralizados e os models adotaram a
  base administrativa compartilhada.
- README principal focado na apresentação do produto e nos caminhos de leitura;
  explicações detalhadas e guias centralizados nas pastas de `docs/`.
- Documento de arquitetura ampliado com dependências, DI e fluxo de implementação.
- Classes públicas, serializers, formulários e casos de uso receberam docstrings sobre
  responsabilidade, entrada, retorno e efeitos relevantes.
- Swagger UI e ReDoc com o tema ouro/escuro do frontend e do Jazzmin.
- Licenciamento alterado para termos source-available, permitindo estudo, modificação
  para uso próprio e redistribuição gratuita, sem autorizar comercialização por terceiros.

## [2.0.0] - 2026-08-31

### Adicionado

- Monorepo com backend Django/DRF e frontend React/Vite.
- Autenticação por cookies JWT, perfil, 2FA, progresso e recompensas.
- Integração configurável com bancos Lineage 2 nos módulos Lucera v2 e Dream v3.
- Carteira, loja, pagamentos, inventário, marketplace e leilões.
- Conteúdo, clãs, feed social, amizades, chat e notificações.
- Jogos, bônus diário, caixas, economia e passe de batalha.
- Docker Compose com PostgreSQL, Redis, Gunicorn, Daphne, Celery, Nginx e frontend de desenvolvimento.
