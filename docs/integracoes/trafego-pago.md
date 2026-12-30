# Tráfego Pago e Analytics (Pixels, Google Ads e Gtag)

O PDL PRO possui suporte nativo e centralizado para ferramentas de tráfego pago,
remarketing e análise de métricas, configuráveis pelo painel administrativo, com variáveis de ambiente
(`.env`) como padrão sem necessidade de alterar o código-fonte da aplicação.

---

## 1. Configuração via `.env`

No seu arquivo `.env` (ou no ambiente de produção/deploy), preencha apenas os serviços
que deseja utilizar. Serviços com valor em branco permanecem completamente desativados
sem sobrecarga na rede ou na renderização do site.

```bash
# --- Tráfego Pago & Analytics ------------------------------------------------
# Google Analytics 4 / Google Tag (ex: G-XXXXXXXXXX ou GT-XXXXXXXXXX)
VITE_GTAG_ID=G-XXXXXXXXXX

# Google Ads Conversion ID (ex: AW-123456789)
VITE_GOOGLE_ADS_ID=AW-123456789

# Google Ads Conversion Label padrão para compras e recargas de moedas (opcional)
VITE_GOOGLE_ADS_CONVERSION_LABEL=AbCdEfGhIjKlMnOpQrS

# Google Tag Manager Container ID (ex: GTM-XXXXXXX)
VITE_GTM_ID=GTM-XXXXXXX

# Meta Pixel (Facebook Pixel ID numérico, ex: 1234567890123456)
VITE_META_PIXEL_ID=1234567890123456

# TikTok Pixel ID (ex: C1234567890)
VITE_TIKTOK_PIXEL_ID=C1234567890
```

> **Atenção:** Em ambiente de produção compilado (`npm run build`), as variáveis
> `VITE_*` são embutidas durante o processo de build do Vite. Se alterar no `.env`
> de produção, reconstrua o bundle com `npm run build` ou reinicie o container Docker
> com os novos argumentos de build.

---

## Precedência e carregamento único

O backend aplica os valores salvos em **Administração → Integrações → Analytics** sobre o `.env`. A SPA aguarda `/public/server/info/` antes de carregar tags; a resposta é autoritativa, inclusive campos vazios. Um ID limpo no painel não reaparece por estar no bundle antigo. Campos ausentes em APIs antigas conservam o fallback; uma falha da API permite o fallback de build.

Com `VITE_GTM_ID` preenchido, somente `gtm.js` é carregado pelo PDL para Google. GA4 e Ads diretos ficam suspensos, mesmo com IDs preenchidos. Os eventos Google são publicados uma única vez no `dataLayer`; configure as tags e conversões correspondentes no contêiner. Sem GTM, o PDL usa a instalação direta. Meta e TikTok continuam independentes.

Recarregue as páginas abertas ao trocar IDs ou alternar entre instalação direta e GTM: remover um elemento `<script>` não desfaz uma biblioteca já executada. Depois de publicar esta correção, valide uma sessão nova no Tag Assistant. Para `page_view`, escolha um único disparo no contêiner: se consumir o evento da SPA, desative o envio automático da tag Google para não contar a mesma visita duas vezes. Consulte [visualizações de página do GA4](https://developers.google.com/analytics/devguides/collection/ga4/views).

Cenários de regressão: API pendente não carrega IDs de build; campo vazio desativa; painel substitui `.env`; falha da API usa fallback; GA4 + GTM não carregam dois scripts; cadastro, login, checkout, compra, evento personalizado e página seguem um único transporte. A API administrativa mantém autenticação e autorização de superusuário.

## Consentimento e diagnóstico

O bootstrap define sincronamente os quatro sinais Google antes da API e das tags.
Os comandos usam `dataLayer.push(arguments)`, conforme o protocolo de `gtag`,
e não arrays comuns. A preferência vigente é restaurada; sem escolha, os sinais
ficam negados. As bibliotecas Google só carregam após uma categoria opcional
ser autorizada, e os eventos analíticos exigem analytics. Pixels diretos Meta e
TikTok só carregam após marketing. Recusar, redefinir ou remover a preferência
em outra aba revoga imediatamente as permissões; `localStorage.clear()` também
é reconhecido. O monitoramento verifica novamente a permissão após seu import.

O PDL publica `pdl_consent_update` no `dataLayer`, com
`pdl_consent.analytics` e `pdl_consent.marketing` booleanos. No **GTM externo**,
configure as tags HTML de Meta para respeitar marketing: bloquear a inicialização
quando falso, inicializar e enviar a primeira visualização quando ficar verdadeiro,
e revogar quando voltar a falso. Não inicialize o mesmo pixel pelo PDL e pelo GTM.
Consent Mode do Google não controla automaticamente tags HTML da Meta. Configure também as tags GA4 para exigir analytics, usando os controles de consentimento do GTM, e evite eventos automáticos após revogação. Se apenas
analytics foi aceito, marketing continua negado mesmo quando o contêiner carrega.
A publicação dessas tags exige acesso ao contêiner e não é realizada pelo deploy do PDL.

Passos para o administrador do GTM:

1. Criar variáveis de camada de dados (versão 2) `pdl_consent.analytics` e
   `pdl_consent.marketing`, com padrão `false`.
2. Nas tags HTML Meta de PageView, CompleteRegistration e DiscordClick, exigir
   marketing verdadeiro. Retirar o disparo incondicional em Inicialização.
3. Usar o evento personalizado `pdl_consent_update` para inicialização tardia:
   quando marketing for verdadeiro, inicializar o pixel uma única vez e enviar
   a primeira visualização uma única vez. Não repetir `init`/PageView a cada atualização.
4. No mesmo evento com marketing falso, executar `fbq('consent', 'revoke')` se
   `fbq` existir; com verdadeiro, conceder. Isso não substitui o bloqueio dos
   acionadores dos eventos de cadastro e Discord.
5. Exigir `analytics_storage` nas tags GA4, verificar aceitação tardia e manter
   um único produtor de `page_view` (tag automática ou evento da SPA).
6. Publicar e validar essas alterações junto com o deploy do PDL. O contêiner
   publicado do cliente permanece fora do controle do repositório.


Valide em sessão limpa: nenhuma tag antes da escolha; após aceitar, confira os
quatro sinais concedidos no Tag Assistant. Repita recusa, categorias independentes,
restauração, aceitação antes/depois da API, revogação e mudança entre abas.
Confira primeira visualização sem duplicação e ausência de eventos analíticos
após revogação. Para atribuição, use links com UTMs e examine Aquisição de tráfego
após processamento: Brasil e internacional podem ser distinguidos por `utm_content`.
Não crie `session_start` manualmente nem prometa recuperar atribuição histórica.
Referência: [Consent Mode do Google](https://developers.google.com/tag-platform/security/guides/consent).

## 2. Ferramentas Suportadas

### Google Analytics 4 & Google Tag (`VITE_GTAG_ID`)
- Carrega o `gtag.js` oficial da Google de forma assíncrona.
- Inicia o **Google Consent Mode v2** com `analytics_storage` e `ad_storage`.
- Registra automaticamente visualizações de página na SPA sem duplicações.
- Aceita várias propriedades (`G-AAA,G-BBB`, cadastradas em lista no admin): um único
  `gtag.js`, um `gtag('config', …)` por ID e cada evento vai para todas. Recusar analytics
  liga o `ga-disable-<ID>` de todas.

### Google Ads Conversion Tracking (`VITE_GOOGLE_ADS_ID`)
- Rastreia campanhas de busca, display, YouTube e rede de parceiros do Google.
- Quando configurado em conjunto com `VITE_GOOGLE_ADS_CONVERSION_LABEL`, dispara o
  evento de conversão `conversion` assim que uma recarga de moedas é aprovada.

### Google Tag Manager (`VITE_GTM_ID`)
- Permite que a equipe de marketing gerencie tags adicionais (ex.: Hotjar, Clarity,
  Twitter/X Pixel, Pinterest) através de contêineres do GTM.
- Aceita **vários contêineres** (lista no painel, ou IDs separados por vírgula no `.env`), por
  exemplo o do site e o de uma agência. Todos carregam na página e dividem o mesmo `dataLayer`.
- Inicializa o `dataLayer` e envia os eventos do Google (`page_view`, `sign_up`,
  `file_download`, permanência…) com consentimento de análise, e os eventos da Meta como
  `pdl_meta` com consentimento de marketing (veja "Pixel de agência por contêiner" na seção 6).

### Meta Pixel (`VITE_META_PIXEL_ID`)
- Rastreamento oficial para anúncios no Facebook e Instagram.
- Integração com `fbevents.js` para retargeting e criação de públicos semelhantes
  (Lookalike) de jogadores e pagantes.
- Suporta `fbq('consent', 'grant')` e `fbq('consent', 'revoke')` integrado ao LGPD.

### TikTok Pixel (`VITE_TIKTOK_PIXEL_ID`)
- Rastreamento para campanhas em vídeo no TikTok.
- Dispara `ttq.page()`, `CompleteRegistration`, `InitiateCheckout` e `CompletePayment`.
- Aceita vários pixels (cadastrados em lista no admin): cada ID é carregado uma vez, como o
  `ttq.load` oficial, e cada evento do navegador vai para todos. Serve para um pixel novo
  treinar com o volume de um já aquecido; não há envio pelo servidor para o TikTok.

---

## 3. Rastreamento Automático na SPA

Por ser uma aplicação de página única (SPA baseada em React e React Router), o sistema
possui o listener `<TrackingRouteListener />` que monitora as trocas de rota:

- **Mudança de URL:** A cada navegação (ex.: de `/` para `/panel/wallet` ou `/shop`),
  o evento `page_view` é enviado automaticamente para o Google Tag **ou** GTM, além de Meta Pixel
  (`PageView`), garantindo contagem exata do funil sem necessidade de recarregar a página.

### Privacidade das URLs (`lib/trackingPrivacy.ts`)

- **Rotas sem métricas:** `/reset-password`, `/verify-email` e `/auth/callback/*` nunca disparam
  `page_view`. Se a visita começa nelas, GTM, gtag e pixels só carregam na próxima página permitida.
- **Tokens fora da barra de endereço:** antes de React, métricas e Sentry iniciarem, `main.tsx`
  remove `token`, `code`, `state` e `link_token` da URL (`history.replaceState`). O valor fica no
  `history.state` e as telas o leem com `useSensitiveParam`, então recarregar continua funcionando.
- **Nome de página limpo:** `page_path` e `page_location` saem sem query string, sem fragmento e
  com identificadores trocados (`/panel/accounts/:login/:charId`). Com gtag direto, o PDL também
  fixa esses valores via `gtag('set', …)` para os eventos seguintes (login, compra).
- **No GTM:** tags configuradas no contêiner que leiam `{{Page URL}}` continuam vendo a URL do
  navegador, que já está sem tokens. Prefira as variáveis `page_path`/`page_location` do evento.
- **Referer:** o site Nginx gerado por `./setup.sh nginx --ssl` envia `Referrer-Policy: no-referrer`
  nessas três rotas.

---

## 4. Eventos de Conversão Pré-Configurados

O sistema já monitora os principais marcos da jornada do jogador no servidor:

| Ação do Usuário | Google Tag (GA4 / Ads) | Meta Pixel | TikTok Pixel |
| :--- | :--- | :--- | :--- |
| **Visualização de Página** | `page_view` | `PageView` | `page` |
| **Cadastro de Nova Conta** | `sign_up` (method: email) | `CompleteRegistration` | `CompleteRegistration` |
| **Login no Painel** | `login` (method: password/2fa) | `Login` (personalizado) | — |
| **Download do client** | `file_download` | `DownloadClient` (personalizado) | `Download` |
| **Voto confirmado** | `vote` | `Vote` (personalizado) | — |
| **Abertura do Checkout** | `begin_checkout` (value, currency) | `InitiateCheckout` | `InitiateCheckout` |
| **Recarga / Compra Confirmada** | `purchase` + `conversion` (Google Ads) | `Purchase` (value, currency, contents) | `CompletePayment` (value, currency) |
| **Conta do jogo criada/vinculada** | — | `GameAccountCreated` (só servidor) | — |
| **Permanência no site** | `Engaged30s`… (mesmo nome) | `Engaged30s`, `Engaged60s`, `Engaged120s`, `Engaged180s`, `QualifiedVisitor`, `ReturningVisitor` (personalizados) | — |

### Eventos de permanência (`lib/engagement.ts`)

Qualificam o público pelo tempo de verdade no site, para todos os pixels cadastrados e pela
Conversions API (mesmo `event_id`, prefixo `eng.`).

| Evento | Quando sai |
| :--- | :--- |
| `Engaged30s` / `Engaged60s` / `Engaged120s` / `Engaged180s` | 30, 60, 120 e 180 segundos **ativos** na sessão |
| `QualifiedVisitor` | 120 segundos ativos **e** pelo menos 2 páginas diferentes |
| `ReturningVisitor` | uma sessão nova em **outro dia** do calendário do visitante |

- **Tempo ativo:** só conta com a aba visível, a janela com foco e alguma interação (mouse,
  toque, tecla ou rolagem) nos últimos 30 segundos. Parado, em outra aba, em outra janela ou
  com o computador suspenso, o relógio para, e volta a andar na próxima interação. Rotas fora do rastreamento (redefinição de senha, verificação de e-mail,
  retorno de login) não contam.
- **Sessão:** o tempo soma entre as páginas da SPA e sobrevive a um recarregamento
  (`sessionStorage`, chave `pdl_engagement`). Cada evento sai no máximo uma vez por sessão.
  As páginas contam sem query string, então `/downloads?utm_source=x` e `/downloads` são a
  mesma página.
- **Consentimento:** sem consentimento de marketing nada é enviado. O tempo continua contando
  só na aba e, se o visitante aceitar depois, os eventos já alcançados saem na hora.
  `ReturningVisitor` guarda o dia da última visita no `localStorage` (`pdl_last_visit_day`)
  só com consentimento, e recusar ou revogar apaga.
- **Parâmetros:** `engaged_seconds` (segundos ativos) e `page_count` (páginas diferentes),
  aceitos pelo servidor como inteiros com limite.
- No GA4/GTM os mesmos nomes saem como evento personalizado, com os mesmos parâmetros.

Todos os eventos Meta saem com `eventID`. Os marcados no navegador também são repetidos
pela Conversions API com o mesmo ID (seção 6); `Purchase` e `GameAccountCreated` são
enviados pelo servidor.

---

## 5. Conformidade com LGPD / GDPR

O PDL PRO inclui gerenciador de consentimento de cookies na SPA:
- **Cookies de Analytics:** Controlam o carregamento e disparo do Google Analytics (`gtag`).
- **Cookies de Marketing:** Controlam o Meta Pixel, TikTok Pixel e tags de remarketing do Google Ads.
- **Google Consent Mode v2:** Ativado nativamente. Se o visitante recusar cookies de
  marketing, o Google Tag opera em modo de modelagem de conversão sem cookies invasivos.
- Ao aceitar os cookies no banner inferior, as permissões são concedidas
  instantaneamente sem necessidade de recarregar a página.

---

## 6. Meta Conversions API (servidor)

O Pixel no navegador perde eventos com adblock, Safari/iOS e abas fechadas. O app
`marketing` repete os eventos pelo servidor na
[Conversions API](https://developers.facebook.com/docs/marketing-api/conversions-api),
com o mesmo `event_id`, e a Meta deduplica as duas cópias.

### Configuração

1. No **Gerenciador de Eventos** da Meta, abra o pixel → **Configurações** → **Conversions API**
   → **Gerar token de acesso**.
2. Em **Admin → Integrações → Analytics**, preencha o **Meta Pixel ID** e, no cartão
   **Meta Conversions API**, o token. Alternativa: `META_CAPI_ACCESS_TOKEN` no `.env`.
   O token é segredo: nunca sai na API nem no bundle.
3. Para validar, copie o código de **Testar eventos** para `META_CAPI_TEST_EVENT_CODE`, aceite
   os cookies num navegador limpo e navegue. Cada evento deve aparecer duas vezes, como
   **Navegador** e **Servidor**, com "Desduplicado". Apague o código depois.
4. Use **Testar conexão** na aba Analytics: o diagnóstico acusa token sem Pixel ID e Pixel ID
   não numérico.

| Variável | Padrão | Uso |
| --- | --- | --- |
| `META_CAPI_ACCESS_TOKEN` | vazio | Liga a Conversions API (exige `VITE_META_PIXEL_ID`). Um token para todos os pixels ou um por pixel, separados por vírgula |
| `META_CAPI_TEST_EVENT_CODE` | vazio | Envia os eventos para "Testar eventos" |
| `META_CAPI_DELIVERY` | `thread` | `thread`: envia após o commit numa thread do processo, sem Redis. `inline`: envia na própria requisição. `queue`: só grava; envio por `flush_meta_events` |
| `META_GRAPH_API_VERSION` | `v26.0` | Versão da Graph API |
| `META_CAPI_TIMEOUT` | `5` | Tempo limite (s) de cada lote |
| `THROTTLE_TRACKING_EVENT` | `120/min` | Limite de eventos por IP/usuário |
| `META_CAPI_FLUSH_ENABLED` | `true` | Agenda `apps.marketing.tasks.flush_meta_events` no Celery beat (a cada minuto) |

### Vários pixels (pixel treinado alimentando um pixel novo)

A Meta não transfere o aprendizado de um pixel para outro. O que dá para fazer é mandar os
mesmos eventos para os dois ao mesmo tempo: o pixel novo passa a receber todo o volume e
treina mais rápido, mas não herda o histórico.

- Em **Admin → Integrações → Analytics & Pixels**, cadastre cada pixel na lista **Meta Pixel ID**
  (campo **Novo Pixel ID** + **Adicionar pixel**; a lixeira remove). A tela recusa ID com
  letras e pixel repetido, e grava a lista em `VITE_META_PIXEL_ID` separada por vírgula, que
  continua sendo o formato do `.env`. O navegador inicia todos e envia cada evento a cada
  pixel do painel com `fbq('trackSingle', …)` / `fbq('trackSingleCustom', …)`, com o mesmo
  `eventID`. Um pixel iniciado por fora (contêiner de agência, plugin) não recebe esses eventos.
- Em **token da Conversions API**, use **um token** (de um usuário do sistema com acesso aos
  dois pixels) ou **um token por pixel**, digitado na coluna **Token da Conversions API** da lista de
  pixels. O token de um pixel tem prioridade sobre o token para todos. Ao reordenar ou remover
  pixels, cada um mantém o seu token; um pixel novo herda o token para todos, e sem ele o
  painel recusa salvar e aponta o pixel sem token. O `.env` continua aceitando a lista na
  mesma ordem dos IDs, separada por vírgula. Quantidades diferentes
  desligam a Conversions API e o **Testar conexão** acusa o erro.
- A fila grava uma cópia do evento por pixel e envia um lote por pixel. Falha num pixel não
  atrasa o outro. Eventos de um pixel retirado da configuração viram falha final
  (`pixel_not_configured`). No admin, a fila tem filtro por pixel.
- O `META_CAPI_TEST_EVENT_CODE` vale para todos os pixels; valide um de cada vez em
  "Testar eventos".
- Alternativa sem código: compartilhar o pixel treinado com a conta de anúncios do cliente no
  Business Manager e usar os públicos e lookalikes dele.

### Pixel de agência por contêiner do GTM

Quando uma agência instala o próprio pixel por um contêiner do GTM:

- Cadastre o contêiner dela na lista **Google Tag Manager**, junto com o do site.
- O site só dispara para os pixels do painel (`trackSingle`), então o pixel dela não recebe
  nada do site por engano. No contêiner dela, as tags também devem usar
  `fbq('trackSingle', 'PIXEL_DELA', …)`; um `fbq('track', …)` sem ID cairia nos pixels do
  painel e duplicaria os eventos.
- Com consentimento de marketing, cada evento da Meta vai ao `dataLayer`:

  ```js
  {
    event: 'pdl_meta',
    meta_event_name: 'CompleteRegistration', // DownloadClient, Engaged60s, PageView…
    meta_event_type: 'track',                // 'trackCustom' nos eventos personalizados
    meta_event_id: 'reg.…',                  // o mesmo eventID do pixel e da Conversions API
    meta_params: { content_name: 'email' },
  }
  ```

  No GTM, um acionador de **Evento personalizado** `pdl_meta` com variáveis da camada de dados
  `meta_event_name`, `meta_event_type`, `meta_event_id` e `meta_params` monta a tag
  `fbq(trackSingle ou trackSingleCustom, 'PIXEL_DELA', nome, params, { eventID })`.
- Pelo contêiner o pixel dela recebe só o navegador. Para ter também a Conversions API com
  deduplicação, cadastre o pixel dela na lista de pixels da Meta do painel com o token dela
  (assim ela nem precisa de tag), ou use o `meta_event_id` numa Conversions API própria.

### Clique do anúncio (`fbc`) até o cadastro

- O `fbclid` da URL de entrada fica guardado como veio, com a hora de chegada: na sessão antes
  do consentimento e no navegador depois dele, por até 90 dias. Troca de página, recarga e
  retorno do Google/Discord não apagam o clique.
- O servidor recebe o cookie `_fbc` do Pixel. Se ele não existir, ou for de um clique mais
  antigo, o site monta `fb.1.<hora do clique em ms>.<fbclid>`. Sem clique, `fbc` vai vazio.
- O `external_id` vai só pela Conversions API; a desduplicação usa o `event_id`.
- Conta nova por Google/Discord envia `CompleteRegistration` com `content_name` `google` ou
  `discord`. O retorno do provedor é uma rota sem tags, então o evento sai na página seguinte.

### Eventos repetidos no Gerenciador de Eventos

- **`PageView` sem `event_id`:** o Pixel dispara um sozinho a cada `history.pushState`. O site
  desliga isso com `fbq.disablePushState = true`, porque já envia o próprio. A opção vale para
  o `fbq` da página inteira: um pixel de agência por GTM deve usar o evento `pdl_meta`.
- **O site manda um evento lógico por ação, por pixel:** um `fbq` no navegador e uma cópia
  pela Conversions API, com o mesmo `event_id`. A Meta junta os dois. Cada pixel deduplica
  sozinho, porque a fila grava e envia uma cópia por pixel.
- **Evento sem `event_id` ou com `content_name` diferente do site** (por exemplo
  `CompleteRegistration` com "Cadastro por email") não vem do código do PDL. O site usa o
  método como `content_name` (`email`) e `event_id` `reg.<uuid>`. Procure a origem em tags
  antigas do GTM (inclusive versões publicadas e não só o espaço de trabalho) e em eventos
  sem código criados pela **Ferramenta de configuração de eventos** da Meta, que vale para
  um pixel só. Esse evento extra só aparece no navegador, então também derruba a cobertura
  da Conversions API e gera o alerta de desduplicação.
- **Conferir um evento:** em **Admin Django → Marketing → Eventos da Conversions API**, busque
  pelo `event_id` (por exemplo `reg.…`). Há uma linha por pixel, com situação, tentativas,
  data de envio, quantos eventos a Meta recebeu no lote e o `fbtrace_id` da resposta (também
  dá para buscar por ele). O log do backend registra cada lote entregue com pixel, IDs dos
  eventos e `fbtrace_id`, sem token nem dados do jogador.
- **O mesmo `event_id` várias vezes pelo servidor** era o envio concorrente corrigido na
  2.13.1 (vários workers pegando o mesmo lote). A Meta já descartava as cópias pelo
  `event_id`, mas elas apareciam em "Testar eventos".
- `Login`, `DownloadClient` e `Vote` são eventos personalizados (`trackCustom`).
  `GameAccountCreated` sai só do servidor, quando o jogador cria ou vincula uma conta do jogo
  no painel com o consentimento de marketing salvo, e não no cadastro do site.

### Como funciona

- **Navegador → servidor.** `lib/tracking.ts` gera o `event_id`, chama
  `fbq(..., { eventID })` e, com consentimento de marketing, envia a cópia para
  `POST /api/v1/public/tracking/meta/events/`. Só a lista fechada é aceita (`PageView`,
  `ViewContent`, `CompleteRegistration`, `Login`, `InitiateCheckout`, `DownloadClient`,
  `Vote`, `Lead`, `Contact` e os eventos de permanência); `custom_data` passa por lista de chaves, valor máximo e
  moeda ISO. Evento sem consentimento ou com a integração desligada responde 202 com
  `queued: false` e um motivo.
- **Advanced Matching.** Com sessão, o servidor junta e-mail, nome, sobrenome, país e ID do
  jogador normalizados e em SHA-256, mais IP, user agent e os cookies `_fbp`/`_fbc` em claro
  (formato exigido pela Meta). Sem `_fbc`, o `fbclid` da URL de entrada vira
  `fb.1.<ms>.<fbclid>`. URLs vão sem query string.
- **Eventos do servidor.** Os ganchos `payment.settled` e `account.linked` geram `Purchase`
  (valor e moeda reais, `event_id = purchase.<pedido>`, igual ao do Pixel na tela da
  carteira) e `GameAccountCreated`. Eles usam o último contexto consentido do jogador; sem
  consentimento guardado, nada é enviado. A compra aprovada por webhook conta mesmo se o
  jogador fechou a página.
- **Fila.** `ConversionEventOutbox` grava um registro por `event_name` + `event_id`
  (duplicatas são ignoradas) e envia em lotes de até 500. Erro de rede, 5xx e limite de
  taxa voltam para a fila até 5 tentativas; token inválido e payload recusado viram falha
  final. Entregas com mais de 7 dias são apagadas. A fila e os perfis aparecem no admin
  Django em **Marketing**, somente leitura.
- **Envio manual/cron:** `python manage.py flush_meta_events [--batches 10] [--purge-days 7]`.

### Atribuição (UTMs na conta)

`lib/attribution.ts` captura `utm_*`, `fbclid`, `gclid`, `ttclid`, referrer externo (sem
query) e página de entrada antes de a SPA redirecionar. Até a escolha de cookies, a origem
fica só no `sessionStorage`; com analytics ou marketing aceitos, também no `localStorage`.
Com sessão, `MarketingSyncBridge` envia consentimento, cookies do Pixel e origem para
`POST /api/v1/customer/tracking/state/`. O `MarketingProfile` guarda a **primeira** origem
(nunca sobrescrita) e a **última**. Recusar cookies apaga `fbp`, `fbc`, IP e user agent do
perfil e a cópia persistente do navegador.

### Públicos sugeridos no Gerenciador de Anúncios

- `DownloadClient` nos últimos 30 dias **sem** `GameAccountCreated` → remarketing de quem baixou
  e não entrou.
- `Purchase` nos últimos 180 dias → base de **Lookalike** (1% Brasil).
- `CompleteRegistration` sem `Purchase` → oferta de primeira recarga.
- `Vote` frequente → jogadores engajados para campanhas de evento.
- `QualifiedVisitor` ou `Engaged120s` sem `CompleteRegistration` → remarketing de quem leu o
  site com atenção e não se cadastrou. `Engaged180s` é uma boa base de **Lookalike** quando
  ainda há poucas compras.
- `ReturningVisitor` sem `CompleteRegistration` → visitante que voltou e ainda não criou conta.

### Próxima etapa: GTM Server-Side

Os eventos já saem com `event_id` estável. Para centralizar Meta, Google Ads, GA4 e TikTok
num subdomínio próprio (`track.seudominio`), publique um contêiner GTM Server e aponte o
GTM web para ele; use o mesmo `event_id` na tag Meta CAPI do contêiner e **desligue** o
token do PDL (`META_CAPI_ACCESS_TOKEN` vazio) para não enviar duas vezes pelo servidor.

