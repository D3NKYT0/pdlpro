# Temas instaláveis

[← Índice](../README.md) · [Fonte única](../projeto/fonte-unica.md) · [Componentes](../desenvolvimento/componentes.md) · [Distribuição](../operacao/distribuicao.md)

> **Atualizado:** 14 de novembro de 2026

O PDL PRO aplica uma única identidade visual às páginas públicas, autenticação, painel do
jogador e administração React. Além de CSS e assets locais, um pacote pode selecionar um
renderer homologado e declarar sua composição, conteúdo e comportamentos no `theme.json`.

O tema `default` é interno, imutável e permanece em `frontend/public/theme/default`. Ele não é
gravado na tabela de pacotes, não pode ser enviado, removido ou sobrescrito e volta a ser usado
quando nenhum tema instalado está ativo. Assets omitidos por um pacote também usam o arquivo
correspondente do default.

## Metadados de compartilhamento

Na distribuição de produção, o Nginx inclui os metadados atuais no HTML inicial
por SSI (`/_site_metadata`, interno), consumindo
`/api/v1/public/server/metadata/`. O fragmento usa `GetServerInfoUseCase`, com a
mesma precedência ambiente → pacote ativo → configuração do admin da API pública.
Título, descrição e imagem Open Graph/Twitter chegam aos crawlers sem JavaScript;
as URLs das imagens são absolutas e os valores são escapados como HTML.

O HTML exige revalidação e o fragmento não usa cache. Alterações de configuração
valem na próxima requisição, mas aplicativos de mensagens podem manter suas
próprias prévias em cache. Se a API estiver indisponível, o SSI usa um head neutro
com `noindex`, sem título ou descrição da plataforma, e mantém a SPA carregável.
Quando a identidade é resolvida no navegador, somente esse `noindex` provisório é
removido. No Vite local, os comentários SSI não são
processados e o React continua sincronizando os metadados após carregar a API.

Sem campos SEO específicos, título e descrição acompanham a identidade do
projeto, inclusive nome/descrição do manifesto de um tema sem `metadados.json`.
O nome do pacote não muda a identidade de um projeto configurado no admin.

`/robots.txt` é encaminhado pelo Nginx (e pelo Vite local) para
`/api/v1/public/server/robots/`. O texto inclui nome e descrição atuais como
comentários, permite a área pública e desautoriza rastreamento de `/panel`,
`/admin` e `/api/`. Não inclui sitemap fictício. Os comentários são reduzidos a
uma linha para conteúdo editorial não virar diretiva. `robots.txt` controla
rastreamento; título e descrição de busca vêm do HTML e do conteúdo. Autenticação
continua protegendo áreas privadas. Mudanças no Google dependem de novo
rastreamento e não apagam resultados existentes imediatamente.

## Carregamento sem expor o tema padrão

`ThemeProvider` aguarda a resposta explícita da API de tema e o carregamento do
CSS instalado antes de montar a interface. A folha precisa conter regras válidas
legíveis na mesma origem; uma resposta HTML ou uma folha vazia não libera a tela.
Erro da API, erro do CSS ou timeout de
5 segundos mantêm o loading e iniciam nova tentativa após 2 segundos. Uma falha
não seleciona o Classic; esse tema só aparece quando a API o retorna como ativo.
Durante atualização, a interface e o CSS anteriores permanecem até a substituição
estar pronta. Refresh e desmontagem cancelam tentativas antigas e seus timers.

O splash HTML começa sem brasão ou wordmark da plataforma. Pode usar o chrome
instalado salvo, mas ignora cache do Classic até confirmar o tema atual. Assets
do default não são exibidos no loader de um tema instalado que não remapeie suas
marcas. Os cenários estão em `ThemeProvider.test.tsx`, `loaderChrome.test.ts`,
`site-metadata-html.test.ts` e nos testes públicos de identidade do backend.

Ao atualizar uma instalação existente, publique o backend e reconstrua a imagem
web com `frontend/nginx.production.conf` e o novo build juntos. Não basta copiar
o JavaScript. Valide o HTML recebido com `curl -s https://seu-dominio/` e confira
`title`, `og:title`, `og:description` e `og:image` sem executar JavaScript.
Os cenários automatizados ficam em `test_site_metadata_html.py` (backend) e
`dev/site-metadata-html.test.ts` (frontend), incluindo atualização, escape e fallback.

## Instalar e ativar

Somente um superadministrador pode alterar a aparência global:

1. Abra **Painel > Administração > Temas**.
2. Na coluna de instalação, selecione um ZIP PDL 2.0 de até 32 MB. A coluna ao lado resume o
   contrato dos temas compatíveis.
3. Instale o pacote. A instalação não o ativa automaticamente.
4. No cartão do pacote, escolha o **template da landing** (Vesperlyn, Ironspine,
   Warhorn…). O ZIP continua dono da marca, textos e artes; o seletor só troca o
   layout do catálogo. Pacotes só-CSS, sem `presentation`, também escolhem: o
   core monta o contrato mínimo com o nome e a descrição do tema.
5. Confira nome, autor e versão e pressione **Ativar**.

Para reverter, ative **PDL Classic**. Um pacote ativo não pode ser removido; primeiro ative o
default ou outra versão. A ativação é transacional e nunca deixa dois temas ativos.
O Classic também escolhe template: `POST /api/v1/staff/themes/default/template/` grava a
preferência sem criar um ZIP. Vazio no campo volta ao chrome interno. O seletor
só troca a composição da landing; cores, logos e o brasão continuam os do Classic.
Hero, CTA e features usam recortes em `images/bg/<id>-*.webp` e
`images/home/<id>-*.webp`: enquadramentos de cenas completas do Classic,
sem colar PNG de personagem. No Classic, **Gemwright** usa o casco de portal
com esses tokens — header em duas faixas, hero em tela cheia com kicker e
dois CTAs, cards de cena, sem countdown (o relógio fica no ZIP que declara
data) e um único brasão no rodapé.

O pacote Valorem de referência pode ser gerado e mantido localmente em
`frontend/theme-packages/valorem-pdl2.zip`. Essa pasta é ignorada pelo Git: pacotes, fontes e
assets comerciais são distribuídos fora do repositório e instalados pelo painel.

`theme-packages/` e `media/` ficam fora do Git. Pacote de cliente não entra em
`frontend/src/`: o core testa o chrome estrutural e o Classic. Toda `url()` do
`theme.css` do ZIP precisa existir no arquivo; o instalador recusa referência
ausente.

O pacote de referência atual usa o identificador `valorem`, a versão `2.1.3` e o renderer
`portal-v1`. Seu conteúdo de autoria pode permanecer em `frontend/theme-packages/valorem/`,
também fora do Git. Para gerar o instalador no PowerShell, execute na raiz do repositório:

```powershell
Compress-Archive `
  -Path frontend/theme-packages/valorem/theme.json,frontend/theme-packages/valorem/theme.css,frontend/theme-packages/valorem/images `
  -DestinationPath frontend/theme-packages/valorem-pdl2.zip `
  -CompressionLevel Optimal -Force
```

Inclua no ZIP somente os arquivos aceitos pelo contrato. Um README de autoria pode ficar ao lado
do manifesto na pasta local, mas não deve ser empacotado porque arquivos Markdown não fazem
parte do formato instalável.

## Contrato do pacote

O ZIP contém seus arquivos diretamente na raiz:

```text
theme.json
theme.css
metadados.json
locales/
  pt.json
  en.json
  es.json
images/
  logo.png
  background.webp
fonts/
  display.woff2
```

Manifesto mínimo:

```json
{
  "schemaVersion": 1,
  "pdlVersion": 2,
  "id": "meu-tema",
  "name": "Meu Tema",
  "version": "1.0.0",
  "author": "Equipe",
  "description": "Identidade visual do servidor.",
  "entrypoint": "theme.css",
  "metadata": "metadados.json",
  "locales": "locales",
  "assets": {
    "images/logo.png": "images/logo.png",
    "images/bg/5.jpg": "images/background.webp"
  }
}
```

`assets` mapeia o nome lógico usado pelo frontend para um arquivo do pacote. O caminho deve ser
relativo e existir no ZIP. Não declare um asset para manter a versão do default. O emblema do
chrome (`PdlSymbol`, nav, rodapé, splash de boot, overlay de rota e auth) lê
`images/pdl-symbol.svg`; um PNG no pacote pode ocupar esse slot
(`images/pdl-symbol.png`). O splash HTML (`#app-bootstrap-loader`) também lê
`--theme-accent`, `--theme-accent-bright` e `--theme-bg-deep`: depois da primeira
visita o chrome fica em `localStorage` (`pdl.loaderChrome`) e o script estático
reabre o loader já com o brasão e o acento do pacote ativo. O splash e o
overlay de rota compartilham o layout clássico com losango: emblema,
wordmark `logo.png`, texto e barra. O contrato público relê o mapa de `assets` do `theme.json` e o
`metadados.json` apontado por `metadata` em `media/themes/<pacote>/`.
`presentation` e `layout` continuam os gravados na instalação, para um ajuste
de arte no media não trocar o template da home.

## Metadados do site

O pacote pode declarar identidade pública em `metadados.json`, apontado por
`theme.json` com `"metadata": "metadados.json"`. Sem o ponteiro o arquivo extra
é recusado. O merge público é **`.env` → tema → admin**: campo vazio no painel
herda o tema ativo e, por último, as variáveis de ambiente. O **nome** (e o
slogan) de **Painel → Administração → Painel e servidor** alimentam também o
header, o rodapé, o aria da marca e o copyright da área pública; tema e `.env`
só entram quando o admin deixa o campo vazio.

O `frontend/index.html` permanece o **shell estático de boot** (título, description,
Open Graph e favicons do Classic). Depois do carregamento, a SPA aplica o overlay
vivo: `SiteMetadataSync` atualiza title/description/OG/Twitter/apple-mobile a partir
do merge admin+tema; o `ThemeProvider` troca todos os `link[rel=icon]`,
`apple-touch-icon` e `mask-icon` pelo `images/favicon.png` (ou `seo.ogImage`) do
pacote e espelha `--theme-accent` em `theme-color` / `msapplication-TileColor`.
“Ver código-fonte” continua mostrando o shell; o Inspecionar após o load mostra a
identidade do tema. Crawlers que não executam JavaScript veem só o shell.

```json
{
  "schemaVersion": 1,
  "site": {
    "name": "Valorem",
    "slogan": "O reino desperta.",
    "description": "Identidade pública do pacote ativo.",
    "title": "Valorem — Lineage 2"
  },
  "seo": {
    "title": "Valorem — Lineage 2 Interlude",
    "description": "Pacote de tema com metadados públicos.",
    "ogTitle": "Valorem — Lineage 2",
    "ogDescription": "Identidade pública do pacote ativo.",
    "ogImage": "images/favicon.png"
  },
  "social": {
    "discordUrl": "https://discord.gg/exemplo",
    "trailerYoutubeId": "Mm19W1PKMFQ"
  },
  "server": {
    "chronicle": "Interlude",
    "maxLevel": 80,
    "rates": { "xp": "x1", "sp": "x1", "adena": "x1", "drop": "x1", "spoil": "x1" },
    "enchant": { "safe": "+3", "max": "+16" },
    "features": ["PvP e guerras de castelo"],
    "notes": { "pvp": "Combate livre.", "start": "Crie a conta mestra." }
  }
}
```

`seo.ogImage` precisa existir em `assets`. Discord exige HTTPS; o trailer é o
id de 11 caracteres do YouTube. A equipe edita os mesmos campos em
**Painel → Administração → Painel e servidor**. `LEGAL_*` continua só no
`.env`. O pacote versiona `metadados.json` junto com o manifesto.

## Locales (i18n do tema)

O pacote pode sobrescrever strings da SPA com overlays por idioma. Em
`theme.json`:

```json
{
  "locales": "locales"
}
```

Arquivos opcionais (pelo menos um quando o ponteiro existe):

```text
locales/pt.json
locales/en.json
locales/es.json
```

Cada arquivo é um objeto cujas chaves de primeiro nível são namespaces da SPA
(`common`, `public`, `auth`, `panel`, `admin`, `help`, `personality`). O merge é
profundo sobre o catálogo embutido; chaves omitidas permanecem as do core.
Exemplo mínimo para customizar o login:

```json
{
  "auth": {
    "login": {
      "title": "Entre no Valorem",
      "submit": "Entrar no reino"
    }
  },
  "public": {
    "footer": {
      "tagline": "O reino desperta."
    }
  }
}
```

Namespaces desconhecidos, JSON vazio e folhas não-string são rejeitados na
instalação. Cada arquivo aceita até 2500 nós (suficiente para o namespace
`public` completo). A API pública expõe as URLs em `locales` no tema ativo; a SPA
baixa e aplica o overlay ao ativar o pacote (e restaura o Classic ao
desativar).

Quando `presentation` for usado, ele deve declarar integralmente o contrato do renderer.
O campo `renderer` escolhe um layout do [catálogo clássico](templates-publicos.md)
(`vesperlyn`, `ironspine`, `wayfarer`…). `portal-v1` e `club-v1` continuam válidos
como aliases de `gemwright` e `vesperlyn`. Os blocos comuns são:

| Bloco | Responsabilidade |
| --- | --- |
| `navigation` | De 1 a 12 links internos do cabeçalho |
| `home.hero` | Título, descrição, countdown ISO 8601 e CTA. `kicker`, `subtitle` e o par `secondaryLabel`/`secondaryTo` nos layouts que usam dois atos |
| `home.features` | De 1 a 12 recursos com assets declarados. A arte vira capa, banca, região ou capítulo conforme o template |
| `home.ranking` | Abas de ranking ligadas aos dados reais do PDL |
| `home.cta` e `home.news` | Conversão e listagem de notícias |
| `home.stats` | 1 a 8 itens (`online`, `chronicle`, `rates`, `status`, `custom`). Obrigatório só se `sections` incluir `stats`. `gemwright` / `portal-v1` não aceitam essa seção |
| `home.pillars` | 1 a 8 pilares de texto. Mesma regra de `stats` |
| `home.sections` | Opcional: ordem e visibilidade. Sem a lista, cada template usa a ordem do catálogo |
| `footer` | Tagline e copyright |
| `shells.auth`, `shells.panel`, `shells.admin` | Marca e contexto das telas internas |

Rotas devem ser internas e iniciar com `/`. Propriedades desconhecidas são rejeitadas, de modo
que erros de digitação não sejam silenciosamente ignorados.

## Layout estrutural

O bloco opcional top-level `layout` declara knobs validados que o `ThemeProvider` injeta como
CSS variables no `html`. Pacotes sem `layout` preservam os defaults atuais.

| Campo | Faixa / valores | CSS variável |
| --- | --- | --- |
| `panel.sidebarWidth` | 200–360 (px) | `--panel-sidebar-width` |
| `panel.density` | `compact` \| `comfortable` \| `spacious` | escala de gap/padding (`--panel-shell-*`) |
| `panel.radius` | 0–24 (px) | `--panel-radius` |
| `public.headerHeight` | 48–160 (px) | `--public-header-height` |
| `public.containerWidth` | 720–1600 (px) | `--public-container-width` |
| `surfaces.buttonPrimary` | caminho lógico em `assets` | `--theme-button-primary` |
| `surfaces.buttonSecondary` | caminho lógico em `assets` | `--theme-button-secondary` |
| `surfaces.buttonTab` | caminho lógico em `assets` | `--theme-button-tab` (Download do header; fallback `images/button/3.png`) |

Exemplo:

```json
{
  "layout": {
    "panel": { "sidebarWidth": 288, "density": "compact", "radius": 6 },
    "public": { "headerHeight": 72, "containerWidth": 1200 },
    "surfaces": {
      "buttonPrimary": "images/button/1.png",
      "buttonSecondary": "images/button/2.png",
      "buttonTab": "images/button/3.png"
    }
  }
}
```

O CSS estrutural do painel (`panel.css`) e botões públicos usam essas variáveis. Assets de arte
de seção (`images/bg/1.png` e `images/bg/2.jpg` … `bg/5.jpg`) também entram como `--theme-art-bg-*` a partir do mapa
`assets`, mesmo sem `layout`. O fundo do `body` no painel/admin lê
`--theme-panel-body-bg` (degradê ou cor); sem o token, cai na foto `images/bg/5.jpg`.
Um pacote que queira só cor e efeitos no painel define esse token e zera
`--theme-art-bg-*`, `--theme-art-shop-hall` e `--theme-art-wallet-promo` nas
superfícies `panel`/`admin`. A central de jogos usa pixel art nos baús do default
(`images/games/box-{common,rare,epic,legendary}{,-ajar,-open}.webp`, tokens `--theme-art-games-box-*`).
Um pacote instalado pode trocar esses arquivos e desligar o
`image-rendering: pixelated` da arte.
A central também usa `images/games/fishing-pond.webp`,
`images/games/fish-{lambari,tilapia,traira,dourado,tucunare,tambaqui,piraiba,surubim,pirarucu,koi,boiuna,serafim}.webp` e
`images/games/monster-default.webp`, os retratos
`images/games/monster-{keltir,wolf,goblin,orc,lizardman,ant,werewolf,ogre,drake,death-knight,queen-ant}.webp`
e os ícones realistas
`images/games/sword-{0-10}.webp` e `images/games/rod-{1-10}.webp` como `--theme-art-games-*`.
A Arena das Feras usa a espada do encante atual (luz de Lineage
que cresce do aço ao glow santo) e aceita textura opcional em
`--theme-art-games-arena`. A pescaria usa a vara do nível atual
(junco no 1 até a divina no 10; nível 11+ reusa a arte 10).
A Mesa da Taverna aceita textura opcional em
`--theme-art-games-chance-felt` e `--theme-art-games-chance-cabinet` (o default
desenha feltro e gabinete só com tokens). A loja do painel usa
`images/shop/hall.png`, `images/shop/crate.png` e `images/shop/coins.png`
(`--theme-art-shop-hall`, `--theme-art-shop-crate`, `--theme-art-shop-coins`)
no hall, nos pacotes e no carrinho. O script `frontend/scripts/paint-box-chests.py` regenera os baús
pixelados do default. `frontend/scripts/paint-fishing-rods.py` confere as dez varas.
Variantes de chrome do painel (`topnav`) ficam para um bump futuro
do renderer; nesta versão o shell permanece sidebar.

## Estilos de página (`pages`)

O bloco opcional top-level `pages` troca o estilo de páginas públicas sem depender do
`presentation`/renderer da home. Sem o bloco (ou com `style: "classic"`), a página clássica
continua igual. A estrutura (ids, ícones, ordem e imagens) fica no `theme.json`; os textos ficam
no `locales/{pt,en,es}.json` do pacote; números (rates, enchant, data de abertura) vêm da
configuração do servidor (admin + `metadados.json`) e entram por interpolação.

| Campo | Valores | Efeito |
| --- | --- | --- |
| `pages.info.style` | `classic` \| `guide` | `/info` como guia: faixa de rates, uma categoria por vez e linhas expansíveis |
| `pages.info.heroImage` | caminho lógico em `assets` | Fundo discreto do cabeçalho do guia |
| `pages.info.categories[]` | 1–8 itens `{ id, icon, items, aliases? }` | `icon`: `compass`, `sparkles`, `swords`, `trophy`, `coins`, `shield`, `book`, `crown`; `items`: 1–12 ids de linha; `aliases`: hashes antigos (`/info#pvp`) |
| `pages.comingSoon.style` | `classic` \| `memories` | Coming Soon com conteúdo à esquerda e galeria de cenas à direita |
| `pages.comingSoon.scenes[]` | 1–12 itens `{ id, asset, focus? }` | Cenas na ordem; `focus` é o `object-position` (`"50% 45%"`) da cena e da miniatura |
| `pages.comingSoon.timeZone` | fuso IANA (`America/Sao_Paulo`) | Fuso exibido na data de abertura; o prazo do countdown não muda |
| `pages.comingSoon.autoplay` | `respect-motion` (padrão) \| `always` | `always` troca as cenas a cada 5 s mesmo com movimento reduzido e sem pausar no ponteiro/foco; Pausar e aba oculta continuam valendo |
| `pages.comingSoon.background` | caminho lógico em `assets` | Fundo fixo da página: a imagem fica parada e o conteúdo rola por cima, com véu escuro para leitura |
| `pages.comingSoon.music` | asset `.mp3` em `assets` | Trilha em loop, iniciada pelo clique (ou Esc) no banner da Coming Soon; botão de som no topo liga/desliga. Vale para os estilos `classic` e `memories` |
| `pages.comingSoon.placement` | `page` (padrão) \| `home` | `home`: com Coming Soon ligado, `/` abre a home clássica com a data e a contagem da abertura entre o slogan e os botões, em vez da página de Coming Soon. Só vale para a home clássica (sem `presentation.renderer` nem template de catálogo); nos demais casos `/` continua na página de Coming Soon |
| `pages.comingSoon.actions[]` | 0–3 itens `{ id, to }` | Botões no lugar de Entrar/Downloads (estilos `classic` e `memories`). `[]` esconde os botões. Texto em `public.comingSoonActions.<id>`; `to` segue a regra de links de `pages.home` |
| `pages.comingSoon.precision` | `days` \| `hours` \| `mins` \| `secs` (padrão) | Menor unidade do relógio na página e na faixa da home; `days` mostra só os dias |
| `pages.comingSoon.openBannerHours` | 0–72 (padrão 0) | Com `placement: "home"`, a faixa mostra "O servidor está aberto!" por essas horas depois da hora marcada, em vez de sumir |
| `pages.home.hero.emblem` | `true` (padrão) \| `false` | `false` esconde o emblema acima do nome do servidor na home clássica |
| `pages.home.hero.align` | `center` (padrão) \| `start` | Alinha nome, slogan, contagem e botões do topo à esquerda |
| `pages.home.actions[]` | 1–3 itens `{ id, to }` | Botões do topo no lugar de Baixar/Criar conta. Texto em `public.homeClassic.actions.<id>` |
| `pages.home.features[]` | 1–3 itens `{ id, to, asset }` | Cards de destaque no lugar dos três padrão. Textos em `public.homeClassic.features.<id>.title` e `.blurb` |
| `pages.home.sections` | lista sem repetir de `features`, `wiki`, `clans`, `rankings`, `trailer`, `community` | Ordem das seções abaixo do topo; as que ficam fora da lista somem. Sem `features`, a seta do topo some |
| `pages.home.rankingTabs` | lista sem repetir de `pvp`, `pk`, `adena`, `clans`, `level`, `olympiad` | Atalhos do ranking mostrados na home, na ordem |
| `pages.site.nav.hide` | lista sem repetir de `info`, `rankings`, `stores`, `wiki`, `news`, `roadmap`, `faq` | Esconde esses itens do menu do site clássico (Início fica sempre). Os recursos desligados no painel continuam escondidos |
| `pages.site.nav.extra[]` | 0–4 itens `{ id, to }` | Links no fim do menu; texto em `public.siteNav.<id>`; `https://` abre em nova aba |
| `pages.site.notice` | `{ id, to?, until? }` | Faixa de aviso no topo do conteúdo, com texto em `public.siteNotice.<id>`. `to` vira link; `until` (ISO com fuso, ex. `2027-03-06T21:00:00Z`) faz a faixa sumir sozinha. O visitante pode fechar; o navegador lembra pelo `id`, então troque o `id` para um aviso novo |
| `pages.site.footer.socials` | `true` \| `false` (padrão) | Mostra no rodapé os ícones das redes cadastradas no painel (WhatsApp, Facebook, Instagram, YouTube, Discord) |

```json
{
  "pages": {
    "info": {
      "style": "guide",
      "heroImage": "images/memories/first-steps.webp",
      "categories": [
        { "id": "general", "icon": "compass", "items": ["fairPlay", "farm"], "aliases": ["geral"] },
        { "id": "enchant", "icon": "shield", "items": ["safe", "weapons"] }
      ]
    },
    "comingSoon": {
      "style": "memories",
      "timeZone": "America/Sao_Paulo",
      "scenes": [
        { "id": "first-steps", "asset": "images/memories/first-steps.webp" },
        { "id": "siege", "asset": "images/memories/siege.webp", "focus": "50% 45%" }
      ]
    }
  }
}
```

Textos no locale do pacote (namespace `public`); chaves ausentes caem no id da linha ou ficam vazias:

```json
{
  "public": {
    "infoGuide": {
      "categories": {
        "general": {
          "label": "Visão geral",
          "title": "A experiência Saga",
          "items": {
            "fairPlay": { "label": "Fair play", "summary": "Anti-bot · 2 clientes/PC", "detail": "Até dois clientes por computador." }
          }
        },
        "enchant": {
          "label": "Encantamento",
          "title": "Conheça os seus limites",
          "items": { "weapons": { "label": "Armas", "summary": "Máximo {{enchant.weapon}}" } }
        }
      }
    },
    "comingSoonMemories": {
      "tagline": "Sua história em Aden ainda não acabou.",
      "scenes": {
        "first-steps": { "category": "O COMEÇO", "caption": "Você lembra do seu primeiro login?", "alt": "Vila inicial", "thumb": "Ver a vila inicial" }
      }
    }
  }
}
```

- Variáveis disponíveis nos textos do guia: `{{name}}`, `{{chronicle}}`, `{{maxLevel}}`,
  `{{rates.xp}}`…, `{{enchant.safe}}`, `{{enchant.max}}`, `{{enchant.weapon}}`,
  `{{enchant.armor}}`, `{{enchant.jewel}}` e `{{notes.*}}`. Os limites por equipamento
  (`weapon`, `armor`, `jewel`) são opcionais em `server.enchant` do `metadados.json` e
  no campo `enchant` do admin.
- Linha sem `detail` aparece sem controle de expansão. Os rótulos genéricos (cabeçalho,
  rates, menu, ações, pausar/reproduzir, acessibilidade) já vêm do core em pt/en/es e
  podem ser sobrescritos pelas mesmas chaves `public.infoGuide.*` e `public.comingSoonMemories.*`.
- Links antigos continuam: `#geral` e `#features` abrem a primeira categoria, `#rates` leva à
  faixa de rates, `#comecar` às ações finais, e cada categoria aceita o próprio `id` e os `aliases`.
- A galeria troca de cena a cada 5 s com dissolvência de 650 ms, pausa com ponteiro/foco,
  com a aba oculta e no botão Pausar, e começa manual com movimento reduzido. Com
  "mostrar informações" ligado na Coming Soon, o botão de descer leva a `#launch-geral`,
  que usa o guia quando `pages.info.style` é `guide`.
- Navegadores só liberam áudio após um gesto do visitante: a música nunca toca sozinha. Depois
  que o visitante desliga, um novo clique no banner não religa; o botão de som religa. O ZIP aceita
  `.mp3` (outros formatos de áudio continuam bloqueados) dentro dos limites de 16 MB por arquivo e
  32 MB por pacote. Confirme a licença da trilha antes de publicar.
- A Coming Soon `memories` repete as brasas subindo da abertura clássica sobre o fundo.
- `pages.home` vale só para a home clássica (sem `presentation.renderer` nem template de
  catálogo); os templates já têm `presentation.home.sections`. Campos omitidos mantêm o padrão.
  `to` aceita rota interna (`/downloads`, `/info#pvp`) ou `https://`, que abre em nova aba;
  outros esquemas são recusados na instalação. Os ids seguem o formato dos slugs (`play-now`).
  Sem texto no locale, o botão mostra o próprio `id`. Exemplo:

  ```json
  "pages": {
    "home": {
      "hero": { "emblem": false, "align": "start" },
      "actions": [
        { "id": "play-now", "to": "/register" },
        { "id": "discord", "to": "https://discord.gg/seu-servidor" }
      ],
      "features": [{ "id": "siege", "to": "/info#pvp", "asset": "images/home/siege.webp" }],
      "sections": ["features", "rankings", "trailer", "community"],
      "rankingTabs": ["pvp", "olympiad", "clans"]
    }
  }
  ```

  ```json
  { "homeClassic": {
      "actions": { "play-now": "Jogue agora", "discord": "Entre no Discord" },
      "features": { "siege": { "title": "Cerco semanal", "blurb": "Todo sábado às 20h" } } } }
  ```
- Com `pages.comingSoon.placement: "home"`, `/` e `/home` exibem a página inicial durante a
  pré-abertura. A faixa usa a data de **Administração → Coming Soon**, o `timeZone` acima e o
  idioma do visitante, e desaparece sozinha ao chegar a hora. Cores pelos tokens `--theme-text`,
  `--theme-accent`, `--theme-accent-bright` e `--theme-bg-deep`. As permissões de cadastro e
  login do painel continuam valendo; a opção só troca o que aparece em `/`. Exemplo:
  `"pages": { "comingSoon": { "style": "classic", "placement": "home", "timeZone": "America/Sao_Paulo" } }`.
- Folhas estruturais remapeáveis: `css/pages/info-guide.css` e
  `css/pages/coming-soon-memories.css` (cores pelos tokens `--theme-*`).

## Estrutura e comportamento

O campo opcional `presentation` seleciona um layout confiável do PDL. O catálogo clássico
tem 20 composições (ver [Templates públicos](templates-publicos.md)): o ZIP aponta o
nome inicial — `ironspine`, `warhorn`, `vesperlyn`… — e o React homologado monta o casco.
Depois da instalação a staff pode trocar esse nome no cartão do tema, sem reenviar o
ZIP. Não há HTML ou JS no pacote. Qualquer template do catálogo tematiza páginas
públicas internas, autenticação, painel e administração. Textos, rotas, itens, assets e
os títulos dos shells `auth`, `panel` e `admin` vêm do pacote. Com `home.sections`, o
pacote controla ordem e quais blocos da home aparecem.

O pacote Valorem usa esse contrato para portar a experiência que existia nos templates Django de
`PDL/SITE`: o HTML virou componentes React sem perder a composição, e o comportamento de
`js/theme.js` virou hooks e eventos testáveis. Isso mantém navegação SPA, autenticação,
acessibilidade e integração com as APIs do PDL 2.0.

JavaScript arbitrário e templates HTML executáveis não são carregados do ZIP. Um arquivo desse
tipo teria acesso à sessão do usuário e permitiria XSS persistente. Novos comportamentos entram
como capacidades versionadas do renderer e podem então ser usados por qualquer tema.

O seletor raiz recomendado é:

```css
:root[data-pdl-theme="meu-tema"] {
  --bg: #080808;
  --bg-panel: #151515;
  --gold: #d4af61;
  --text: #f4f1e9;
  --muted: #aaa298;
  --border: rgba(212, 175, 97, .25);
  --panel-sidebar-width: 288px;
  --panel-radius: 6px;
  --panel-text: #f4f1e9;
  --panel-muted: #aaa298;
  --panel-gold: #d4af61;
  --panel-gold-bright: #e6c77d;
  --panel-box-epic: #c4a6e8;
  --panel-box-legendary: var(--panel-gold-bright);
  --panel-surface: #151515;
  --panel-border: rgba(212, 175, 97, .25);
  --theme-text: var(--panel-text);
  --theme-muted: var(--panel-muted);
  --theme-accent: var(--panel-gold);
  --theme-accent-bright: var(--panel-gold-bright);
  --theme-surface: var(--panel-surface);
  --theme-border: var(--panel-border);
  --theme-bg-deep: #100e0b;
  --theme-store-sell: var(--theme-accent, #c5a161);
  --theme-store-buy: var(--theme-info, #6aa8c9);
  --theme-store-package: var(--theme-epic, #c4a6e8);
  --theme-store-craft: var(--theme-success, #7ebc8a);
}
```

Seletores de contexto disponíveis: `html.pdl-public`, `html.pdl-panel`,
`[data-theme-surface="public|auth|panel|admin|overlay"]`, `html[data-panel-density]` e os componentes
compartilhados com `data-theme-part` (`button`, `card`, `page-header`, `admin-category`, `field`, `tabs`, `toast-host`,
`home`, `panel-topbar`, `notification-center` e estados de consulta). Os heróis do admin
(`AdminHeader`, hub, suporte, segurança e observação) usam `page-header` + `--theme-art-bg-*`. O caminho default sempre marca essas superfícies no shell público,
autenticação, painel e toasts. O identificador do pacote é aplicado como `data-pdl-theme` no elemento
`html`; renderers também recebem `data-pdl-renderer`.

O CSS de features do painel (ajuda/companheiro, programas do jogador e painéis admin como
relatórios financeiros, itens customizados e observação de itens) consome tokens `--theme-*` e
`--panel-*` (texto, muted, accent, surface, border, fundo profundo). As folhas estruturais
(`coming-soon.css`, `panel.css`, `auth.css`, `templates.css`, páginas públicas e chrome compartilhado) pintam
bordas, glows e barras (progresso do painel, fragmentos, HP, loader, `program-meter`,
`<progress>` do help/Denkynho, thumbs de scroll, o play do trailer da home e os
balões de fala do companheiro) com `color-mix` desses tokens — o ouro clássico
fica só como fallback. Pacotes personalizam essas cores via `theme.css`; os
fallbacks hex preservam a aparência default quando o token não existe.
A vitrine pública de lojas usa `--theme-store-sell`, `--theme-store-buy`,
`--theme-store-package` e `--theme-store-craft` para a cor predominante de cada tipo.

As folhas estruturais em `/theme/public` e `/theme/pages` entram na lista de estilos do default via
chaves lógicas `css/public/*` e `css/pages/*` (por exemplo `css/pages/coming-soon.css`,
`css/pages/club.css` e `css/pages/templates.css`). Fontes e
ícones externos usam `vendor/fonts-public.css`, `vendor/fonts-panel.css` e `vendor/font-awesome.css`
(fallback CDN). Um pacote pode remapear qualquer uma dessas chaves em `assets` sem alterar o
entrypoint. A página Coming Soon é superfície pública tematizada
(`data-theme-surface="public"`, `data-theme-page="coming-soon"`) e carrega
`css/pages/coming-soon.css` pela lista de estilos do tema, não por import local.
O vídeo de entrada do botão Entrar fica em `videos/coming-soon/video.mp4` e é resolvido
por `themeVideo` (o mesmo mapa `assets` do pacote).
O hero da home lê `images/video.mp4` (paisagem) e `images/video-mobile.mp4`
(recorte 9:16), com `video-poster.jpg` / `video-mobile-poster.jpg`. O instalador
aceita `.mp4` nesses assets para o pacote substituir o Classic.

## Segurança e limites

O instalador lê cada entrada e nunca chama a extração direta do ZIP. São bloqueados:

- caminhos absolutos, `..`, nomes duplicados e links simbólicos;
- JavaScript, HTML executável, SVG e extensões não permitidas;
- `@import`, URLs externas, Data URLs e referências a arquivos ausentes no CSS;
- pacotes com mais de 256 arquivos, 64 MB expandidos ou compressão suspeita;
- o identificador reservado `default` e versões fora do contrato PDL 2.0.

Os arquivos são gravados primeiro em diretório temporário e publicados por movimentação
atômica. Falhas de validação ou banco removem o estágio sem alterar o tema ativo.

## Armazenamento e publicação

Pacotes ficam em `MEDIA_ROOT/themes/<tema>/<versão-hash>/` e são entregues sob
`/media/themes/`. Em produção, o volume `media_files` já é compartilhado entre Django, workers
e Nginx. `backend/media/` também é ignorado pelo Git. Preserve o volume `media_files` em
upgrades e backups; ele é a fonte persistente dos temas instalados.

No deploy, o entrypoint cria `/app/media/themes`, ajusta o dono para o processo Django e
libera leitura (`a+rX`) para o Nginx do container `web`, que monta o mesmo volume com
outro uid. Sem isso o CSS ativo existe em disco e a API responde, mas `/media/themes/`
volta **403**. O instalador também cria `MEDIA_ROOT/themes` com todos os diretórios pais,
tornando seguros tanto o primeiro deploy com volume vazio quanto uma execução local sem
a pasta criada. Cada ZIP publicado recebe `0644`/`0755` para o mesmo motivo.

O endpoint público `GET /api/v1/public/theme/` informa o tema ativo, já com o
`presentation.renderer` resolvido para o template escolhido na staff. A administração
usa `/api/v1/staff/themes/` e `POST /api/v1/staff/themes/<id>/template/`; não exponha
essas operações sem autenticação e papel de superusuário. `selected_template` vazio
continua usando o `renderer` gravado no ZIP.

## Validação

Além das suítes completas do projeto, confira:

```bash
cd backend
python -m pytest apps/themes/tests

cd ../frontend
npm run test:run -- src/theme/ThemeProvider.test.tsx src/theme/theme.test.tsx src/theme/renderers.test.ts src/theme/templates src/theme/accent-chrome.test.ts src/components/themes/PortalTheme.test.tsx src/components/themes/ClubTheme.test.tsx src/components/auth/AuthPanel.test.tsx src/components/layout/PrivateLayout.test.tsx src/pages/admin/AdminThemesPage.test.tsx src/services/domain/theme.service.test.ts
```

Homologue o catálogo de componentes, uma página pública, autenticação e painel em desktop e
celular. Verifique também a restauração do default depois de ativar um pacote.

O controle de recursos usa os tokens semânticos `--panel-success`, `--panel-danger` e `--panel-info`, derivados de `--theme-success`, `--theme-danger` e `--theme-info`, com fallback embutido. Categorias também usam `--panel-gold-bright` e `--panel-box-epic`. Pacotes podem remapear essas cores e as partes `resource-*` sem alterar o componente. Animações são desligadas quando o usuário prefere movimento reduzido.

### Papéis e delegação de acesso

As partes `role-badge` (com `data-role`) e `access-preview` permitem personalizar a lista de usuários e o diálogo de papéis. Os tokens opcionais `--theme-role-player`, `--theme-role-admin`, `--theme-role-editor`, `--theme-role-moderator`, `--theme-role-promoter`, `--theme-role-partner`, `--theme-role-support`, `--theme-role-supporter` e `--theme-role-staff` usam como fallback as cores semânticas existentes (`info`, `success`, `danger`, `warning`, `epic` e destaque dourado). Texto e ícones permanecem presentes: cor não representa autorização. Os botões reutilizam as variantes compartilhadas, e o diálogo mantém rolagem e composição responsiva.

### Vídeo em todos os layouts

Os 20 layouts do catálogo reproduzem o vídeo do tema na abertura, incluindo o PDL Classic e os aliases legados. A composição escolhida permanece a mesma: `ThemeHeroSurface` mantém o elemento de abertura, seus textos, ações e demais seções e insere `ThemeHeroVideo` como fundo. Não é preciso trocar o renderer para habilitar o vídeo. Nos layouts que abrem por ranking, mural ou números, o vídeo ocupa esse quadro inicial existente. Fundos estáticos internos de Warhorn e Twinwake não encobrem a reprodução.

O player usa `assets["images/video.mp4"]` ou o vídeo interno quando o pacote não declara esse asset. No celular, prefere `images/video-mobile.mp4`; se apenas o vídeo do pacote estiver disponível, usa essa fonte. Falha no arquivo móvel tenta o desktop e falha final mantém o poster. A atualização do tema ativo troca a fonte mesmo quando seu identificador permanece igual. O player mantém autoplay sem áudio, loop e reprodução inline. O tema pode definir `--theme-hero-video-height` e `--theme-hero-video-position`; o vídeo não recebe cliques nem altera a geometria das ações.

Uma lista explícita de seções sem `hero` desabilita o vídeo. Quando a lista não é informada, os padrões do layout mantêm a abertura animada.

A navegação móvel usa um ciclo compartilhado: cada destino aparece uma vez; Escape, o botão Fechar e a seleção de uma rota encerram o menu. O foco permanece no diálogo e retorna ao controle anterior; a rolagem original do documento é restaurada. Menus compridos rolam dentro da tela. A navegação lateral do Ironspine não sobrepõe o diálogo, e o Gemwright aplica sua estrutura de portal também a pacotes instalados.

É necessário publicar o frontend atualizado. Um ZIP contém CSS, assets e configuração, sem JavaScript, e não acrescenta suporte a vídeo a uma SPA antiga. Depois da atualização, mantenha qualquer layout desejado no painel. A matriz `PublicTemplates.test.tsx` cobre as rotas e os menus; `AdminThemesPage.test.tsx` cobre as 20 escolhas para Classic e pacote instalado; `ThemeProvider.test.tsx` cobre a atualização do player e `ThemeHeroVideo.test.tsx` cobre fontes e falhas. A API possui a matriz equivalente de seleção em `apps/themes/tests/test_theme_api.py`. Na homologação, confira avanço de `currentTime`, visibilidade do vídeo e menu no desktop e celular; somente encontrar a tag ou `autoplay` não comprova movimento.
