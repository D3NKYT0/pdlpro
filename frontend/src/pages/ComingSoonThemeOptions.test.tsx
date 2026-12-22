// @vitest-environment jsdom
import '@testing-library/jest-dom/vitest'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { cleanup, render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import i18n from '../i18n'
import { serverApi } from '../services/api'
import type { ApiServerInfo } from '../services/types'
import { useTheme } from '../theme/ThemeProvider'
import { ComingSoonPage } from './ComingSoonPage'

vi.mock('../services/api', () => ({ serverApi: { status: vi.fn() } }))
vi.mock('../theme/ThemeProvider', () => ({ useTheme: vi.fn() }))

const info = {
  name: 'Imperium',
  description: 'Servidor de testes',
  coming_soon: true,
  coming_soon_show_info: false,
  coming_soon_show_champions: false,
  coming_soon_title: 'O portal se abre',
  coming_soon_at: '2027-01-03T00:00:00Z',
} as ApiServerInfo

function withTheme(comingSoon: Record<string, unknown>) {
  vi.mocked(useTheme).mockReturnValue({ presentation: null, pages: { comingSoon: { style: 'classic', ...comingSoon } } } as never)
}

function mount() {
  render(
    <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
      <MemoryRouter initialEntries={['/']}>
        <Routes>
          <Route path="/" element={<ComingSoonPage info={info} />} />
          <Route path="/register" element={<p>Tela de cadastro</p>} />
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>,
  )
}

beforeEach(async () => {
  vi.spyOn(Date, 'now').mockReturnValue(new Date('2027-01-01T20:30:15Z').getTime())
  vi.mocked(serverApi.status).mockResolvedValue({ game_online: false, login_online: true, players_online: 0 })
  vi.mocked(useTheme).mockReturnValue({ presentation: null, pages: null } as never)
  await i18n.changeLanguage('pt')
  i18n.addResourceBundle('pt', 'public', { comingSoonActions: { 'pre-register': 'Pré-cadastro', discord: 'Discord oficial' } }, true, true)
})

afterEach(() => {
  cleanup()
  vi.restoreAllMocks()
})

it('sem opções mantém Entrar e Downloads e os quatro blocos do relógio', () => {
  mount()
  expect(screen.getByRole('link', { name: 'Entrar' })).toHaveAttribute('href', '/login')
  expect(screen.getByRole('link', { name: 'Download' })).toHaveAttribute('href', '/downloads')
  expect(document.querySelectorAll('.launch-gate__unit')).toHaveLength(4)
})

it('troca os botões pelos do tema, com link interno e externo', async () => {
  withTheme({ actions: [{ id: 'pre-register', to: '/register' }, { id: 'discord', to: 'https://discord.gg/imperium' }] })
  mount()
  const actions = document.querySelector('.launch-gate__actions') as HTMLElement
  expect(within(actions).queryByRole('link', { name: 'Entrar' })).not.toBeInTheDocument()
  const discord = within(actions).getByRole('link', { name: 'Discord oficial' })
  expect(discord).toHaveAttribute('href', 'https://discord.gg/imperium')
  expect(discord).toHaveAttribute('target', '_blank')
  await userEvent.click(within(actions).getByRole('link', { name: 'Pré-cadastro' }))
  expect(await screen.findByText('Tela de cadastro')).toBeVisible()
})

it('lista vazia esconde os botões', () => {
  withTheme({ actions: [] })
  mount()
  expect(document.querySelector('.launch-gate__actions')).toBeNull()
  expect(screen.queryByRole('link', { name: 'Entrar' })).not.toBeInTheDocument()
})

it.each([
  ['days', ['01']],
  ['hours', ['01', '03']],
  ['mins', ['01', '03', '29']],
])('precision %s mostra só as unidades até ela', (precision, values) => {
  withTheme({ precision })
  mount()
  const shown = [...document.querySelectorAll('.launch-gate__value')].map((node) => node.textContent)
  expect(shown).toEqual(values)
})
