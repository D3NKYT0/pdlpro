# Arquitetura do PDL PRO

[← Índice](../README.md) · [Fonte única](../projeto/fonte-unica.md)

> **Atualizado:** 25 de setembro de 2026

## Visão geral

O PDL PRO usa uma arquitetura modular em camadas. O backend separa regras de negócio de Django, banco de dados e transporte HTTP; o frontend concentra o acesso à API em serviços próprios.

```text
Browser
   │
   ├── HTTP ──────> Nginx ─────> Django/DRF ──> caso de uso ──> porta ──> adaptador
   │                                      │                         ├── PostgreSQL
   │                                      │                         ├── Redis
   │                                      │                         └── MySQL Lineage 2
   │
   └── WebSocket ─> Nginx ─────> Daphne/Channels ────────────────> serviços de aplicação
```

## Regra de dependência

```text
presentation ──> application ──> domain
      │                │
      └──> infrastructure ─────> domain
```

| Camada | Local | Responsabilidade |
|---|---|---|
| Domínio | `backend/apps/<app>/domain/` | Entidades, exceções, políticas e interfaces |
| Aplicação | `backend/apps/<app>/application/` | Casos de uso, entradas e orquestração |
| Infraestrutura | `backend/apps/<app>/infrastructure/` | ORM, repositórios, gateways e providers |
| Apresentação | `backend/apps/<app>/presentation/` | Views, serializers, consumers e URLs |

Direção das dependências para novos fluxos:

- o domínio não importa Django, DRF ou SQLAlchemy;
- a aplicação depende de interfaces do domínio, não de implementações concretas;
- infraestrutura implementa as portas e conhece detalhes externos;
- apresentação trata HTTP/WebSocket e delega a regra ao caso de uso;
- consultas do banco Lineage ficam nos catálogos SQL da infraestrutura.

A estrutura em camadas com DI cobre os apps de negócio. Application e presentation não
acessam ORM nem importam ``infrastructure``: só portas/domain e ``UnitOfWork``. Adaptadores
Django e middlewares de catálogo ficam em ``infrastructure/``. Staff consome portas admin dos
apps donos; autenticação resolve ``IAuthSessionService`` (usuário ORM; cookies JWT
montados na presentation). Seed de preview resolve ``IPreviewSeedService`` (ORM no adaptador).

## Injeção de dependência

Nos apps que usam DI, o `AppConfig.ready()` registra um `AppProvider`. O catálogo compõe o container raiz quando `DependencyInjection.root()` é usado pela primeira vez. Os módulos sem provider usam suas próprias entradas de serviço/view.

O `DependencyInjectionMiddleware` cria um escopo por requisição. Views derivadas de `InjectedAPIView` usam `self.resolve(TipoDoCasoDeUso)`; o container inspeciona o construtor tipado e injeta as dependências registradas.

Lifetimes:

| Lifetime | Uso |
|---|---|
| `SINGLETON` | Uma instância no processo, adequada a objetos imutáveis e pools |
| `SCOPED` | Uma instância por requisição, normalmente repositórios e políticas |
| `TRANSIENT` | Nova instância a cada resolução, normalmente casos de uso |

Não mantenha estado específico de usuário em singletons.

## Módulos de negócio

| App | Responsabilidade principal |
|---|---|
| `accounts` | Usuários, autenticação, e-mail, 2FA (TOTP cifrado e códigos de recuperação) e progresso |
| `server` | Status, contas, personagens, rankings e gateway Lineage |
| `wallet` | Saldo, transferências e bônus de compra |
| `shop` | Catálogo, carrinho e checkout |
| `payment` | Pedidos, provedores e webhooks de pagamento |
| `inventory` | Itens, depósito, retirada e troca |
| `marketplace` | Anúncios e compra de personagens |
| `auction` | Leilões e lances |
| `content` | Notícias, wiki, calendário, FAQ, downloads e legais |
| `games` | Minigames, recompensas, economia e passe de batalha |
| `communication` | Notificações e push |
| `staff` | Endpoints operacionais do sistema |
| `programs` | Apoiadores, comissões, roadmap e ativação de recursos |
| `support` | Chamados e atendimento ao jogador |
| `themes` | Instalação segura, ativação e publicação de temas globais |

`common/` contém capacidades transversais, como container de DI, middleware, paginação, permissões, contrato de erro e suporte a OpenAPI.

Código exclusivo de um cliente **não** entra em `apps/`. Use
[`backend/extensions/`](../../backend/extensions/) e o guia
[Extensões de cliente](extensoes.md) (`PDL_EXTENSION_APPS`, `extensions.surface`,
ganchos `IHookBus`, recursos `ext.<id>.<slug>`).

## Integração com o Lineage 2

`ILineageGateway` isola a aplicação do schema do servidor:

1. `ServerProvider` lê `LINEAGE_DB_ENABLED` e `LINEAGE_QUERY_MODULE` já com o overlay das Integrações do painel. Quando o painel muda um desses valores, o overlay recompõe o container (`DependencyInjection.build()`); o middleware HTTP e o sinal `task_prerun` do Celery aplicam o overlay em cada processo.
2. Desabilitado: registra `NullLineageGateway`, mantendo status por socket e respostas sem banco do jogo.
3. Habilitado: carrega o `LineageQueryCatalog` selecionado e registra `SqlAlchemyLineageGateway`.
4. O catálogo usa consultas conhecidas em `queries/<módulo>/` do core e, se
   houver, o overlay em `extensions/<cliente>/infrastructure/lineage/queries/`.

Para um fork de servidor, prefira SQL na **extensão** (overlay do dialeto ou
pasta nova) em vez de patchar o core. O contrato (`-- name:`, parâmetros) é o
mesmo dos catálogos embutidos. Não aceite nomes de arquivos ou SQL arbitrário
pelo admin ou pela API.

## Frontend

O frontend é uma SPA em camadas leves (sem container DI). A regra de negócio permanece no
backend; o client adapta HTTP e orquestra UI:

```text
pages/components (presentation)
  → services/api.ts (barrel)
  → services/domain/*Api (adapters)
  → services/infra/http.ts (transporte)
lib/ = helpers puros (sem HTTP)
hooks/ = ciclo de UI (pending/erro/toast), sem paths de API
```

Regras:

- páginas e componentes de feature importam API/tipos de ``services/api.ts``, não de
  ``domain/*.service`` nem de ``infra/http`` (exceto testes que precisam de
  ``resetHttpClient``);
- ``fetch`` só em ``http.ts`` (CSRF, cookies, refresh, ``ApiError``);
- ``gamesApi`` cobre gameplay do jogador; ``programsApi`` cobre resources/roadmap/supporters;
  ``staffGameContentApi`` cobre CRUD staff de conteúdo de jogos;
- invalidação TanStack Query sempre com ``queryKey`` escopada (``useProgramAction`` exige a lista);
- sem Inversify/tsyringe: composition root em ``AppProviders`` + objetos ``*Api``.

`TanStack Query` mantém cache e estado assíncrono. Páginas protegidas passam por `RequireAuth`.

O tema global segue um fluxo separado de apresentação:

```text
ThemeProvider ──> /api/v1/public/theme/ ──> CSS e assets em /media/themes/
      │
      └──> renderer homologado ──> superfícies public/auth/panel/admin
```

O backend valida o ZIP, publica os arquivos de forma atômica e expõe apenas metadados,
rotas internas e caminhos locais. O frontend nunca executa HTML ou JavaScript fornecido
pelo pacote. O `default` não é um registro de banco e permanece disponível como fallback.

Camadas e contratos atuais: este guia e [Frontend](../desenvolvimento/frontend.md).
Não há PDF de migração em `docs/` — o estado válido é o código + estes Markdown.

## Como implementar uma mudança

Os guias de [uso dos apps](apps.md) e de [componentes compartilhados](common.md) detalham as classes, mostram exemplos de resolução de casos de uso e explicam os limites de transações, identificadores e autorização. Consulte também as docstrings junto às implementações.

Para um novo caso de uso no backend:

1. Modele entidade, exceção ou interface no domínio.
2. Crie uma classe de caso de uso com entrada tipada na aplicação.
3. Implemente repositório ou gateway na infraestrutura.
4. Registre interface, implementação e caso de uso no provider do app.
5. Adicione serializer, view fina e rota no namespace correto.
6. Exponha um serviço de domínio no frontend, se necessário.
7. Cubra regras, autorização e integração HTTP com testes.
8. Atualize OpenAPI, documentação e changelog quando o contrato público mudar.

Escolha do namespace:

- `auth`: criação e manutenção da sessão;
- `public`: leitura anônima;
- `shared`: capacidades autenticadas compartilhadas;
- `customer`: operações de negócio do jogador;
- `staff`: ferramentas e configurações restritas à equipe;
- `system`: health, versão e webhooks de infraestrutura.

## Contratos transversais

- Erros de API usam `error_code`, `message`, `details` e `request_id`.
- O middleware aceita ou gera `X-Request-ID` e o devolve na resposta.
- Listagens paginadas usam `count`, `total_pages`, `next`, `previous` e `results`.
- O tamanho padrão da página é 20; `page_size` é limitado a 50.
- Endpoints são autenticados por padrão; exceções públicas devem declarar `AllowAny`.
