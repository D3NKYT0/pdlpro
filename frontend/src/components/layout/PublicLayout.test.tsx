// @vitest-environment jsdom
import '@testing-library/jest-dom/vitest'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { cleanup, render, screen } from '@testing-library/react'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import { serverApi } from '../../services/api'
import { PublicLayout } from './PublicLayout'
import { useTheme } from '../../theme/ThemeProvider'

vi.mock('../../theme/useDefaultTheme', () => ({ useDefaultTheme: () => undefined }))
vi.mock('../../theme/ThemeProvider', () => ({ useTheme: vi.fn() }))
vi.mock('../../services/domain/server.service', () => ({ serverApi: { info: vi.fn(), status: vi.fn() } }))
vi.mock('./SiteNav', () => ({ SiteNav: () => <nav>Site nav</nav> }))
vi.mock('./SiteFooter', () => ({ SiteFooter: () => <footer>Site footer</footer> }))

function mount(path = '/') {
  render(
    <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
      <MemoryRouter initialEntries={[path]}>
        <Routes>
          <Route element={<PublicLayout />}>
            <Route index element={<h1>Home normal</h1>} />
            <Route path="home" element={<h1>Landing</h1>} />
            <Route path="news" element={<h1>Notícias</h1>} />
          </Route>
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>,
  )
}

beforeEach(() => {
  vi.mocked(useTheme).mockReturnValue({ id: 'default', presentation: null } as ReturnType<typeof useTheme>)
  vi.mocked(serverApi.info).mockResolvedValue({
    name: 'Imperium',
    description: 'Reino',
    chronicle: 'Interlude',
    rates: {},
    enchant: {},
    max_level: 80,
    features: [],
    notes: {},
    coming_soon: true,
    coming_soon_show_info: false,
    coming_soon_title: 'Lançamento Imperium',
    coming_soon_subtitle: 'Contagem oficial',
    coming_soon_at: '2027-06-01T18:00:00Z',
  } as never)
  vi.mocked(serverApi.status).mockResolvedValue({ game_online: false, login_online: true, players_online: 0 })
})

afterEach(() => {
  cleanup()
  vi.restoreAllMocks()
})

it('substitui o chrome público pela página de lançamento na home', async () => {
  vi.spyOn(Date, 'now').mockReturnValue(new Date('2027-05-31T18:00:00Z').getTime())
  mount('/')
  expect(await screen.findByRole('heading', { name: 'Lançamento Imperium' })).toBeVisible()
  expect(screen.getByLabelText('Contagem regressiva do lançamento')).toBeVisible()
  expect(screen.getByRole('link', { name: 'Entrar' })).toBeVisible()
  expect(screen.queryByText('Site nav')).not.toBeInTheDocument()
  expect(screen.queryByText('Home normal')).not.toBeInTheDocument()
})

it('mantém a landing acessível em /home durante o Coming Soon', async () => {
  mount('/home')
  expect(await screen.findByRole('heading', { name: 'Landing' })).toBeVisible()
  expect(screen.getByText('Site nav')).toBeVisible()
  expect(screen.queryByLabelText('Contagem regressiva do lançamento')).not.toBeInTheDocument()
})

const HOME_PLACEMENT = { comingSoon: { style: 'classic', placement: 'home' } }

it.each([['/', 'Home normal'], ['/home', 'Landing']])('com placement home abre a home em %s durante a pré-abertura', async (path, heading) => {
  vi.mocked(useTheme).mockReturnValue({ id: 'qualquer', presentation: null, pages: HOME_PLACEMENT } as ReturnType<typeof useTheme>)
  mount(path)
  expect(await screen.findByRole('heading', { name: heading })).toBeVisible()
  expect(screen.getByText('Site nav')).toBeVisible()
})

it.each([
  ['sem a opção', { id: 'saga', presentation: null }],
  ['placement page', { id: 'saga', presentation: null, pages: { comingSoon: { style: 'classic', placement: 'page' } } }],
  ['template de catálogo', { id: 'saga', selected_template: 'vesperlyn', pages: HOME_PLACEMENT }],
])('mantém a tela de abertura em / (%s)', async (_label, theme) => {
  vi.mocked(useTheme).mockReturnValue(theme as ReturnType<typeof useTheme>)
  mount('/')
  expect(await screen.findByRole('heading', { name: 'Lançamento Imperium' })).toBeVisible()
})

it('redireciona /home para a home quando o Coming Soon está desligado', async () => {
  vi.mocked(serverApi.info).mockResolvedValue({
    name: 'Imperium',
    description: 'Reino',
    chronicle: 'Interlude',
    rates: {},
    enchant: {},
    max_level: 80,
    features: [],
    notes: {},
    coming_soon: false,
    coming_soon_show_info: false,
    coming_soon_title: '',
    coming_soon_subtitle: '',
    coming_soon_at: null,
  } as never)
  mount('/home')
  expect(await screen.findByRole('heading', { name: 'Home normal' })).toBeVisible()
})

it('mantém o chrome nas demais rotas públicas', async () => {
  mount('/news')
  expect(await screen.findByRole('heading', { name: 'Notícias' })).toBeVisible()
  expect(screen.getByText('Site nav')).toBeVisible()
  expect(screen.getByRole('heading', { name: 'Notícias' }).closest('[data-theme-surface="public"]')).not.toBeNull()
})
