// @vitest-environment jsdom
import '@testing-library/jest-dom/vitest'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { cleanup, render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import { contentApi, programsApi, serverApi } from '../services/api'
import { HomePage } from './HomePage'
import { ResourceControlsProvider } from '../contexts/ResourceControlsContext'

vi.mock('../theme/ThemeProvider', () => ({
  useTheme: vi.fn(() => ({ presentation: null, name: undefined, description: undefined })),
}))
vi.mock('../services/domain/content.service', () => ({
  contentApi: { news: vi.fn(), wiki: vi.fn() },
}))
vi.mock('../services/domain/programs.service', () => ({
  programsApi: { resources: vi.fn() },
}))
vi.mock('../services/domain/server.service', () => ({
  serverApi: { status: vi.fn(), rankings: vi.fn(), info: vi.fn() },
}))

function mount() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  render(
    <QueryClientProvider client={client}>
      <MemoryRouter>
        <HomePage />
      </MemoryRouter>
    </QueryClientProvider>,
  )
}

beforeEach(async () => {
  vi.clearAllMocks()
  const { useTheme } = await import('../theme/ThemeProvider')
  vi.mocked(useTheme).mockReturnValue({ presentation: null, name: undefined, description: undefined } as never)
  vi.mocked(serverApi.status).mockResolvedValue({ players_online: 12, game_online: true, login_online: true } as never)
  vi.mocked(serverApi.rankings).mockResolvedValue([{ position: 1, name: 'Dawn', value: 9800 }])
  vi.mocked(serverApi.info).mockResolvedValue({
    name: 'PDL PRO',
    description: '',
    site_name_customized: false,
  } as never)
  vi.mocked(programsApi.resources).mockResolvedValue([])
  vi.mocked(contentApi.news).mockResolvedValue([])
  vi.mocked(contentApi.wiki).mockResolvedValue([])
})

afterEach(() => {
  cleanup()
  vi.restoreAllMocks()
})

it('exibe pilares autênticos do Lineage com destinos reais', async () => {
  mount()

  expect(await screen.findByRole('heading', { name: /Crônica, castelos e a glória que definem o Lineage/i })).toBeVisible()
  expect(screen.getByText('No mundo de Aden')).toBeVisible()

  const rates = screen.getByRole('link', { name: /Crônica e Rates/i })
  const siege = screen.getByRole('link', { name: /Guerra de Castelos/i })
  const fame = screen.getByRole('link', { name: /Hall da Fama/i })

  expect(rates).toHaveAttribute('href', '/info#rates')
  expect(siege).toHaveAttribute('href', '/info#pvp')
  expect(fame).toHaveAttribute('href', '/rankings')

  expect(screen.getByText('Progressão, economia e o ritmo do reino')).toBeVisible()
  expect(screen.getByText('Siege, clãs e o domínio de Aden')).toBeVisible()
  expect(screen.getByText('PvP, olimpíada e os melhores clãs')).toBeVisible()

  expect(screen.queryByText('Missões Personalizadas')).not.toBeInTheDocument()
  expect(screen.queryByText('Eventos e Recompensas')).not.toBeInTheDocument()
  expect(screen.queryByText(/servidor mais atualizado, moderno e estável/i)).not.toBeInTheDocument()
})

it('usa artes próprias do PDL nos destaques e mantém o guardião central', async () => {
  mount()
  await screen.findByRole('link', { name: /Crônica e Rates/i })

  const cards = [...document.querySelectorAll('.home-features .f-list a > div')].map((node) => node.getAttribute('style') ?? '')
  expect(cards).toHaveLength(3)
  expect(cards[0]).toContain('home/chronicle-rates-v2.webp')
  expect(cards[1]).toContain('home/castle-siege-v2.webp')
  expect(cards[2]).toContain('home/hall-of-fame-v2.webp')
  expect(document.querySelector('.home-features .character img')).toHaveAttribute(
    'src',
    expect.stringContaining('home/aden-guardian-v2.webp'),
  )
})

it('no tema saga a home clássica fica só com o fundo, sem o guardião flutuante', async () => {
  const { useTheme } = await import('../theme/ThemeProvider')
  vi.mocked(useTheme).mockReturnValue({
    id: 'saga',
    presentation: null,
    builtin: false,
    name: 'Saga Club',
  } as never)

  mount()
  await screen.findByRole('link', { name: /Crônica e Rates/i })

  expect(document.querySelector('.home-features .character')).not.toBeInTheDocument()
  expect(document.querySelector('.f .character')).not.toBeInTheDocument()
  expect(document.querySelector('.trailer-section')?.getAttribute('style')).toContain('home/cinematic-clean.jpg')
  expect(document.querySelector('.trailer-section')?.getAttribute('style')).not.toContain('cinematic-elf')
})

const HOME_PLACEMENT = { comingSoon: { style: 'classic', placement: 'home' } }

it.each([true, false])('com placement home, a faixa fica entre o slogan e as ações conforme o Coming Soon (%s)', async (active) => {
  const { useTheme } = await import('../theme/ThemeProvider')
  vi.mocked(useTheme).mockReturnValue({ id: 'qualquer', presentation: null, pages: HOME_PLACEMENT } as never)
  vi.mocked(serverApi.info).mockResolvedValue({
    name: 'Saga Club', site_name_customized: true,
    coming_soon: active, coming_soon_at: '2099-03-06T21:00:00Z',
  } as never)
  mount()
  await screen.findByRole('heading', { name: 'Saga Club' })
  const description = document.querySelector('.hero-description')
  const actions = document.querySelector('.h-link')
  if (active) {
    const strip = screen.getByRole('timer').closest('.home-opening')
    expect(description?.nextElementSibling).toBe(strip)
    expect(strip?.nextElementSibling).toBe(actions)
  } else {
    expect(screen.queryByRole('timer')).not.toBeInTheDocument()
    expect(description?.nextElementSibling).toBe(actions)
  }
})

it.each([
  ['sem pages', { id: 'saga', presentation: null }],
  ['placement page', { id: 'saga', presentation: null, pages: { comingSoon: { style: 'classic', placement: 'page' } } }],
])('sem placement home a home não mostra a contagem (%s)', async (_label, theme) => {
  const { useTheme } = await import('../theme/ThemeProvider')
  vi.mocked(useTheme).mockReturnValue(theme as never)
  vi.mocked(serverApi.info).mockResolvedValue({
    name: 'Saga Club', site_name_customized: true,
    coming_soon: true, coming_soon_at: '2099-03-06T21:00:00Z',
  } as never)
  mount()
  await screen.findByRole('heading', { name: 'Saga Club' })
  expect(screen.queryByRole('timer')).not.toBeInTheDocument()
})

it('aplica cenários próprios às demais alas da página inicial', async () => {
  mount()
  await screen.findByRole('heading', { name: /Guias, crônica e o que move Aden/i })

  expect(document.querySelector('.home-wiki')?.getAttribute('style')).toContain('home/archive-v2.webp')
  expect(document.querySelector('.home-clans')?.getAttribute('style')).toContain('home/clans-v2.webp')
  expect(document.querySelector('.home-rankings')?.getAttribute('style')).toContain('home/rankings-v2.webp')
  expect(document.querySelector('.trailer-section')?.getAttribute('style')).toContain('home/cinematic-v2.webp')
})

it('carrega o iframe do trailer só após o clique no facade', async () => {
  const user = userEvent.setup()
  mount()
  await screen.findByRole('heading', { name: /Trailer Oficial/i })

  expect(document.querySelector('.trailer-frame-inner iframe')).toBeNull()
  const play = screen.getByRole('button', { name: /Reproduzir trailer oficial/i })
  expect(play).toBeVisible()

  await user.click(play)

  const iframe = document.querySelector('.trailer-frame-inner iframe')
  expect(iframe).toHaveAttribute('src', expect.stringContaining('youtube-nocookie.com/embed/Mm19W1PKMFQ'))
  expect(iframe).toHaveAttribute('title', 'Trailer oficial')
  expect(screen.queryByRole('button', { name: /Reproduzir trailer oficial/i })).not.toBeInTheDocument()
})

it('mantém o atalho de scroll do hero apontando para os pilares', async () => {
  mount()
  await screen.findByRole('link', { name: /Baixe o Jogo/i })

  const scrollCue = document.querySelector('.h-scroll a')
  expect(scrollCue).toHaveAttribute('href', '#features')
  expect(document.querySelector('#features')).toBeTruthy()
})

it('expõe pilares e arquivos como listas empilháveis no mobile', async () => {
  mount()
  await screen.findByRole('link', { name: /Crônica e Rates/i })

  expect(document.querySelector('.home-features .f-list')).toBeTruthy()
  expect(document.querySelectorAll('.home-features .f-list > a')).toHaveLength(3)
  expect(document.querySelector('.home-wiki .w-list')).toBeTruthy()
  expect(document.querySelector('.home-wiki .w-list .wiki')).toBeTruthy()
  expect(document.querySelectorAll('.home-wiki .w-list a.update')).toHaveLength(2)
})

it('mostra guias e crônica autênticos quando wiki e notícias estão vazios', async () => {
  mount()

  expect(await screen.findByRole('heading', { name: /Guias, crônica e o que move Aden/i })).toBeVisible()
  expect(screen.getByText('Arquivos do reino')).toBeVisible()

  expect(screen.getByRole('link', { name: /Rates e progressão/i })).toHaveAttribute('href', '/info#rates')
  expect(screen.getByRole('link', { name: /Encantamento/i })).toHaveAttribute('href', '/info#enchant')
  expect(screen.getByRole('link', { name: /Siege e castelos/i })).toHaveAttribute('href', '/info#pvp')
  expect(screen.getByRole('link', { name: /Primeiros passos/i })).toHaveAttribute('href', '/info#comecar')
  expect(screen.getByRole('link', { name: /Perguntas frequentes/i })).toHaveAttribute('href', '/faq')

  expect(screen.getByRole('link', { name: /Notícias do reino/i })).toHaveAttribute('href', '/news')
  expect(screen.getByRole('link', { name: /Roadmap e próximos passos/i })).toHaveAttribute('href', '/roadmap')
  expect(screen.getByText('Crônica')).toBeVisible()
  expect(screen.getByText('Temporada')).toBeVisible()

  expect(screen.queryByText('Guias do jogo')).not.toBeInTheDocument()
  expect(screen.queryByText('Classes e raças')).not.toBeInTheDocument()
  expect(screen.queryByText(/Wiki e Atualizações do Lineage/i)).not.toBeInTheDocument()
})

it('prioriza páginas e notícias publicadas na seção de crônica', async () => {
  vi.mocked(contentApi.wiki).mockResolvedValue([
    { id: '1', slug: 'siege', title: 'Guia de Siege', summary: 'Conquiste castelos', category: 'PvP' },
  ] as never)
  vi.mocked(contentApi.news).mockResolvedValue([
    { id: '9', slug: 'patch-80', title: 'Patch do castelo', excerpt: 'Siege', published_at: '2026-09-02T12:00:00Z' },
  ] as never)

  mount()

  expect(await screen.findByRole('link', { name: /Guia de Siege/i })).toHaveAttribute('href', '/wiki/siege')
  expect(screen.getByRole('link', { name: /Patch do castelo/i })).toHaveAttribute('href', '/news/patch-80')
  expect(contentApi.news).toHaveBeenCalledWith('pt')
  expect(contentApi.wiki).toHaveBeenCalledWith(undefined, 'pt')
  expect(screen.queryByRole('link', { name: /Rates e progressão/i })).not.toBeInTheDocument()
  expect(screen.queryByRole('link', { name: /Notícias do reino/i })).not.toBeInTheDocument()
})

it('não consulta nem exibe wiki quando o recurso está desabilitado', async () => {
  vi.mocked(programsApi.resources).mockResolvedValue([{ code: 'wiki', enabled: false }] as never)

  mount()
  await screen.findByRole('link', { name: /Baixe o Jogo/i })

  expect(contentApi.wiki).not.toHaveBeenCalled()
  expect(screen.queryByRole('heading', { name: /Guias e Enciclopédia/i })).not.toBeInTheDocument()
  expect(screen.queryByRole('link', { name: /Abrir enciclopédia/i })).not.toBeInTheDocument()
})

it('marca a home default com data-theme-part e usa nome/descrição de pacote customizado', async () => {
  const { useTheme } = await import('../theme/ThemeProvider')
  vi.mocked(useTheme).mockReturnValue({
    presentation: null,
    builtin: false,
    name: 'Reino Temático',
    description: 'Descrição do pacote de tema',
  } as never)

  mount()
  await screen.findByRole('link', { name: /Baixe o Jogo/i })

  expect(document.querySelector('[data-theme-part="home"]')).toBeTruthy()
  expect(screen.getByRole('heading', { level: 1, name: 'Reino Temático' })).toBeVisible()
  expect(screen.getByText(/Descrição do pacote de tema/)).toBeVisible()
})

it('usa o nome salvo no painel quando a identidade foi customizada', async () => {
  vi.mocked(serverApi.info).mockResolvedValue({
    name: 'Imperium',
    description: 'O reino oficial',
    site_name_customized: true,
    site_description_customized: true,
  } as never)
  mount()
  expect(await screen.findByRole('heading', { level: 1, name: 'Imperium' })).toBeVisible()
  expect(screen.getByText(/O reino oficial/)).toBeVisible()
})

it('no tema builtin usa o copy de marketing traduzível, não o nome do pacote', async () => {
  const { useTheme } = await import('../theme/ThemeProvider')
  vi.mocked(useTheme).mockReturnValue({
    presentation: null,
    builtin: true,
    name: 'PDL Classic',
    description: 'Visual clássico do PDL PRO — Aden, tipografia e a identidade original.',
  } as never)

  mount()
  await screen.findByRole('link', { name: /Baixe o Jogo/i })

  expect(screen.getByRole('heading', { level: 1, name: 'Inicie sua Jornada em Lineage Agora!' })).toBeVisible()
  expect(screen.getByText(/Onde Lendas Nascem/)).toBeVisible()
  expect(screen.queryByText('PDL Classic')).not.toBeInTheDocument()
})

const CLASSIC_HOME = {
  hero: { emblem: false, align: 'start' },
  actions: [
    { id: 'play-now', to: '/register' },
    { id: 'discord', to: 'https://discord.gg/saga' },
  ],
  features: [{ id: 'siege', to: 'https://wiki.example/siege', asset: 'images/siege.webp' }],
  sections: ['rankings', 'features'],
  rankingTabs: ['olympiad', 'pvp'],
}

it('aplica os ajustes de pages.home na home clássica', async () => {
  const { default: i18n } = await import('../i18n')
  i18n.addResourceBundle('pt', 'public', {
    homeClassic: {
      actions: { 'play-now': 'Jogue agora', discord: 'Entre no Discord' },
      features: { siege: { title: 'Cerco semanal', blurb: 'Todo sábado às 20h' } },
    },
  }, true, true)
  const { useTheme } = await import('../theme/ThemeProvider')
  vi.mocked(useTheme).mockReturnValue({ presentation: null, pages: { home: CLASSIC_HOME } } as never)
  mount()

  const hero = (await screen.findByRole('link', { name: 'Jogue agora' })).closest('section')
  expect(hero).toHaveAttribute('data-hero-align', 'start')
  expect(hero?.querySelector('.h-logo')).toBeNull()
  expect(screen.getByRole('link', { name: 'Jogue agora' })).toHaveAttribute('href', '/register')
  const discord = screen.getByRole('link', { name: 'Entre no Discord' })
  expect(discord).toHaveAttribute('href', 'https://discord.gg/saga')
  expect(discord).toHaveAttribute('target', '_blank')
  expect(screen.queryByRole('link', { name: /Baixe o Jogo/i })).not.toBeInTheDocument()

  const feature = screen.getByRole('link', { name: /Cerco semanal/ })
  expect(feature).toHaveAttribute('href', 'https://wiki.example/siege')
  expect(feature).toHaveTextContent('Todo sábado às 20h')
  expect(feature.closest('.f-list')?.children).toHaveLength(1)

  const order = [...document.querySelectorAll('[data-theme-part="home"] > section')].map((node) => node.className)
  expect(order).toEqual(['h', 'home-rankings', 'f home-features'])
  expect(document.querySelector('.trailer-section')).toBeNull()
  expect(document.querySelector('.home-clans')).toBeNull()

  const tiles = [...document.querySelectorAll('.ranking-tile')].map((node) => node.getAttribute('href'))
  expect(tiles).toEqual(['/rankings?tab=olympiad', '/rankings?tab=pvp'])
})

it('sem a seção de destaques a seta do topo some', async () => {
  const { useTheme } = await import('../theme/ThemeProvider')
  vi.mocked(useTheme).mockReturnValue({ presentation: null, pages: { home: { sections: ['clans'] } } } as never)
  mount()
  await screen.findByRole('link', { name: /Baixe o Jogo/i })
  expect(document.querySelector('.h-scroll')).toBeNull()
  expect(document.querySelector('.home-clans')).not.toBeNull()
  expect(document.querySelector('.h-logo')).not.toBeNull()
})

function mountWithResources() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  render(
    <QueryClientProvider client={client}>
      <ResourceControlsProvider>
        <MemoryRouter>
          <HomePage />
        </MemoryRouter>
      </ResourceControlsProvider>
    </QueryClientProvider>,
  )
}

function clanStat() {
  const label = within(document.querySelector('.server-plaque') as HTMLElement).queryByText('Clãs')
  return label?.parentElement?.querySelector('strong')?.textContent
}

it('ranking de clãs desativado some da home sem consultar a API', async () => {
  vi.mocked(programsApi.resources).mockResolvedValue([{ code: 'rankings-clans', enabled: false }] as never)
  mountWithResources()
  await screen.findByRole('heading', { name: /Guias, crônica e o que move Aden/i })
  await waitFor(() => expect(programsApi.resources).toHaveBeenCalled())

  await waitFor(() => expect(document.querySelector('a[href="/rankings?tab=pvp"]')).toBeInTheDocument())
  expect(document.querySelector('.home-clans')).not.toBeInTheDocument()
  expect(clanStat()).toBeUndefined()
  // O atalho para a aba de clãs também some: ele levaria a outra classificação.
  expect(document.querySelector('a[href="/rankings?tab=clans"]')).not.toBeInTheDocument()
  expect(serverApi.rankings).not.toHaveBeenCalledWith('clans', expect.anything())
})

it('contador de clãs indica quando há mais clãs que as posições publicadas', async () => {
  vi.mocked(serverApi.rankings).mockResolvedValue(
    Array.from({ length: 50 }, (_, index) => ({ position: index + 1, name: `Clã ${index}`, value: 100 - index })),
  )
  mount()

  await waitFor(() => expect(clanStat()).toBe('50+'))
  expect(serverApi.rankings).toHaveBeenCalledWith('clans', 50)
})

it('contador de clãs mostra o total exato abaixo do limite', async () => {
  mount()

  await waitFor(() => expect(clanStat()).toBe('1'))
})

it('falha ao consultar clãs não vira zero no contador', async () => {
  vi.mocked(serverApi.rankings).mockRejectedValue(new Error('offline'))
  mount()

  await waitFor(() => expect(clanStat()).toBe('—'))
})
