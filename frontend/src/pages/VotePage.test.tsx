// @vitest-environment jsdom
import '@testing-library/jest-dom/vitest'
import { act, cleanup, render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import toast from 'react-hot-toast'
import { ApiError, voteApi, type VotePanel } from '../services/api'
import i18n from '../i18n'
import { VotePage } from './VotePage'
import { trackVote } from '../lib/tracking'

vi.mock('../components/ItemIcon', () => ({ ItemIcon: () => null }))
vi.mock('../services/domain/programs.service', () => ({ programsApi: { resources: vi.fn().mockResolvedValue([]) } }))
vi.mock('../services/domain/vote.service', () => ({ voteApi: { panel: vi.fn(), claim: vi.fn() }, staffVoteApi: {} }))
vi.mock('react-hot-toast', () => ({ default: { success: vi.fn(), error: vi.fn() } }))
vi.mock('../lib/tracking', () => ({ trackVote: vi.fn() }))

const NOW = '2026-12-05T12:00:00Z'

function panel(overrides: Partial<VotePanel> = {}): VotePanel {
  return {
    enabled: true,
    delivery_mode: 'bag',
    server_time: NOW,
    sites: [
      {
        id: 'jbr',
        name: 'Top L2JBrasil',
        provider: 'l2jbrasil',
        homepage: 'https://top.l2jbrasil.com/',
        banner_url: '',
        vote_url: 'https://top.l2jbrasil.com/index.php?a=in&u=pdl&player_id=abc',
        cooldown_hours: 12,
        last_vote_at: null,
        next_vote_at: null,
        available: true,
        rewards: [
          { kind: 'item', item_id: 57, name: 'Adena', quantity: 1000, chance: 100 },
          { kind: 'item', item_id: 4037, name: 'Coin of Luck', quantity: 1, chance: 25 },
        ],
      },
      {
        id: 'tz',
        name: 'L2Topzone',
        provider: 'l2topzone',
        homepage: 'https://l2topzone.com/',
        banner_url: 'https://cdn.example/topzone.gif',
        vote_url: 'https://l2topzone.com/vote/id/1',
        cooldown_hours: 12,
        last_vote_at: '2026-12-05T06:00:00Z',
        next_vote_at: '2026-12-05T18:00:00Z',
        available: false,
        rewards: [{ kind: 'tokens', quantity: 3, chance: 100 }],
      },
    ],
    stats: { total: 14, month: 5, available: 1 },
    combo: { window_hours: 12, rewards: [{ kind: 'tokens', quantity: 20, chance: 100 }], progress: 1, total: 2, claimed: false },
    ranking: [
      { position: 1, name: 'Denky', votes: 30 },
      { position: 2, name: 'Aria', votes: 1 },
    ],
    history: [],
    characters: [],
    ...overrides,
  }
}

let client: QueryClient

beforeEach(() => {
  vi.resetAllMocks()
  vi.useFakeTimers({ shouldAdvanceTime: true, now: new Date(NOW) })
  client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
})

afterEach(async () => {
  cleanup()
  client.clear()
  vi.useRealTimers()
  await i18n.changeLanguage('pt')
})

function mount() {
  render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={['/panel/vote']}><VotePage /></MemoryRouter>
    </QueryClientProvider>,
  )
  return userEvent.setup({ advanceTimers: vi.advanceTimersByTime })
}

it('mostra os topsites com link de voto, chance, recarga, combo e ranking', async () => {
  vi.mocked(voteApi.panel).mockResolvedValue(panel())
  mount()
  expect(screen.getByRole('heading', { level: 1, name: 'Vote e ganhe' })).toBeVisible()
  const jbr = await screen.findByRole('article', { name: 'Top L2JBrasil' })
  expect(within(jbr).getByRole('link', { name: /votar agora/i })).toHaveAttribute('href', 'https://top.l2jbrasil.com/index.php?a=in&u=pdl&player_id=abc')
  expect(within(jbr).getByRole('link', { name: /votar agora/i })).toHaveAttribute('target', '_blank')
  expect(within(jbr).getByText(/25% de chance/)).toBeVisible()
  expect(within(jbr).getByRole('button', { name: /resgatar recompensa/i })).toBeEnabled()

  const topzone = screen.getByRole('article', { name: 'L2Topzone' })
  expect(within(topzone).queryByRole('button', { name: /resgatar/i })).toBeNull()
  expect(within(topzone).getByText(/^(06:00:0[01]|05:59:59)$/)).toBeVisible()
  expect(within(topzone).getByRole('progressbar', { name: 'Recarga do voto em L2Topzone' })).toHaveAttribute('aria-valuenow', '50')
  await act(async () => { vi.advanceTimersByTime(2000) })
  expect(within(topzone).getByText(/^05:59:5[7-9]$/)).toBeVisible()

  expect(screen.getByText('Vote em todos os topsites')).toBeVisible()
  expect(screen.getByText('1/2')).toBeVisible()
  expect(screen.getByText('Denky')).toBeVisible()
  expect(screen.getByText('30 votos')).toBeVisible()
  expect(screen.getByText('1 voto')).toBeVisible()
  expect(screen.getByText('5')).toBeVisible()
})

it('troca o banner que não carrega pela sigla do topsite', async () => {
  vi.mocked(voteApi.panel).mockResolvedValue(panel())
  mount()
  const topzone = await screen.findByRole('article', { name: 'L2Topzone' })
  const banner = topzone.querySelector('.vote-site-banner img')
  expect(banner).not.toBeNull()
  expect(within(topzone).queryByText('TO')).toBeNull()
  await act(async () => { banner!.dispatchEvent(new Event('error')) })
  expect(topzone.querySelector('.vote-site-banner img')).toBeNull()
  expect(within(topzone).getByText('TO')).toBeInTheDocument()
  // Sem banner, a sigla ignora o prefixo "L2"/"Top" em vez de mostrar "TO" para todos.
  const jbr = screen.getByRole('article', { name: 'Top L2JBrasil' })
  expect(within(jbr).getByText('JB')).toBeInTheDocument()
})

it('resgata após votar, mostra o prêmio e bloqueia o clique repetido', async () => {
  vi.mocked(voteApi.panel).mockResolvedValue(panel())
  let resolveClaim: (value: Awaited<ReturnType<typeof voteApi.claim>>) => void = () => undefined
  vi.mocked(voteApi.claim).mockReturnValue(new Promise((resolve) => { resolveClaim = resolve }))
  const user = mount()
  const jbr = await screen.findByRole('article', { name: 'Top L2JBrasil' })
  await user.click(within(jbr).getByRole('link', { name: /votar agora/i }))
  expect(within(jbr).getByText(/aguarde alguns segundos/i)).toBeVisible()
  const button = within(jbr).getByRole('button', { name: /resgatar recompensa/i })
  await user.click(button)
  expect(within(jbr).getByRole('button', { name: /conferindo/i })).toBeDisabled()
  await user.click(within(jbr).getByRole('button', { name: /conferindo/i }))
  expect(voteApi.claim).toHaveBeenCalledTimes(1)
  expect(voteApi.claim).toHaveBeenCalledWith('jbr', undefined)

  const after = panel({
    sites: panel().sites.map((site) => site.id === 'jbr' ? { ...site, available: false, next_vote_at: '2026-12-06T00:00:00Z', last_vote_at: NOW } : site),
    history: [{ id: 'h1', kind: 'vote', topsite: 'Top L2JBrasil', rewards: [{ kind: 'item', item_id: 57, name: 'Adena', quantity: 1000 }], delivered_to: 'bag', created_at: NOW }],
  })
  await act(async () => {
    resolveClaim({ granted: [{ kind: 'item', item_id: 57, name: 'Adena', quantity: 1000 }], combo: [{ kind: 'tokens', quantity: 20 }], delivered_to: 'bag', panel: after })
  })
  await waitFor(() => expect(toast.success).toHaveBeenCalledWith('Voto em Top L2JBrasil confirmado! Você recebeu: 1000× Adena.'))
  expect(toast.success).toHaveBeenCalledWith('Combo completo! Bônus: 20× Fichas.')
  expect(trackVote).toHaveBeenCalledExactlyOnceWith('Top L2JBrasil')
  expect(within(screen.getByRole('article', { name: 'Top L2JBrasil' })).queryByRole('button', { name: /resgatar/i })).toBeNull()
  expect(screen.getByText(/na bag do painel/)).toBeVisible()
})

it('mostra o motivo quando o topsite ainda não confirmou o voto', async () => {
  vi.mocked(voteApi.panel).mockResolvedValue(panel())
  vi.mocked(voteApi.claim).mockRejectedValue(new ApiError('O topsite ainda não confirmou o seu voto.', 400, 'VOTE_NOT_CONFIRMED', { ip: '187.62.77.133' }))
  const user = mount()
  const jbr = await screen.findByRole('article', { name: 'Top L2JBrasil' })
  await user.click(within(jbr).getByRole('button', { name: /resgatar recompensa/i }))
  expect(await screen.findByRole('alert')).toHaveTextContent('O topsite ainda não confirmou o seu voto.')
  expect(screen.getByText(/IP conferido no topsite: 187\.62\.77\.133/)).toBeVisible()
  expect(toast.success).not.toHaveBeenCalled()
  expect(trackVote).not.toHaveBeenCalled()
  expect(within(jbr).getByRole('button', { name: /resgatar recompensa/i })).toBeEnabled()
})

it('na entrega ao personagem envia o personagem escolhido', async () => {
  vi.mocked(voteApi.panel).mockResolvedValue(panel({
    delivery_mode: 'character',
    characters: [
      { login: 'conta1', char_id: 7, name: 'Guerreiro', level: 80, online: false },
      { login: 'conta1', char_id: 9, name: 'Mago', level: 76, online: false },
    ],
  }))
  vi.mocked(voteApi.claim).mockResolvedValue({ granted: [], combo: null, delivered_to: 'Mago', panel: panel() })
  const user = mount()
  await screen.findByRole('article', { name: 'Top L2JBrasil' })
  expect(screen.getByText(/direto para o personagem/i)).toBeVisible()
  await user.click(screen.getByRole('combobox', { name: 'Personagem que recebe' }))
  await user.click(screen.getByRole('option', { name: /Mago/ }))
  await user.click(within(screen.getByRole('article', { name: 'Top L2JBrasil' })).getByRole('button', { name: /resgatar recompensa/i }))
  await waitFor(() => expect(voteApi.claim).toHaveBeenCalledWith('jbr', { login: 'conta1', char_id: 9 }))
  expect(toast.success).toHaveBeenCalledWith('Voto em Top L2JBrasil confirmado! Desta vez o sorteio não trouxe prêmios.')
})

it('sem personagem na entrega ao jogo, o resgate fica bloqueado', async () => {
  vi.mocked(voteApi.panel).mockResolvedValue(panel({ delivery_mode: 'character', characters: [] }))
  mount()
  const jbr = await screen.findByRole('article', { name: 'Top L2JBrasil' })
  expect(screen.getByText(/vincule uma conta de jogo/i)).toBeVisible()
  expect(within(jbr).getByRole('button', { name: /resgatar recompensa/i })).toBeDisabled()
})

it('informa quando a votação está pausada ou sem topsites', async () => {
  vi.mocked(voteApi.panel).mockResolvedValueOnce(panel({ enabled: false }))
  mount()
  expect(await screen.findByText(/votação está pausada/i)).toBeVisible()
  expect(screen.queryByRole('article')).toBeNull()
  cleanup()
  client.clear()
  vi.mocked(voteApi.panel).mockResolvedValueOnce(panel({ sites: [], combo: null, ranking: [] }))
  mount()
  expect(await screen.findByText('Nenhum topsite disponível no momento.')).toBeVisible()
  expect(screen.getByText('Seus votos resgatados aparecerão aqui.')).toBeVisible()
})

it('mostra o erro de carregamento', async () => {
  vi.mocked(voteApi.panel).mockRejectedValue(new Error('Falha ao carregar votos'))
  mount()
  expect(await screen.findByRole('alert')).toHaveTextContent('Falha ao carregar votos')
})

it('fala inglês quando o idioma muda', async () => {
  await i18n.changeLanguage('en')
  vi.mocked(voteApi.panel).mockResolvedValue(panel())
  mount()
  expect(await screen.findByRole('heading', { level: 1, name: 'Vote and earn' })).toBeVisible()
  expect(screen.getAllByRole('button', { name: /claim reward/i })[0]).toBeVisible()
})
