// @vitest-environment jsdom
import '@testing-library/jest-dom/vitest'
import { cleanup, render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import toast from 'react-hot-toast'
import { ApiError, staffVoteApi, type StaffTopsite, type StaffVoteConfig } from '../../services/api'
import { AdminVotePage } from './AdminVotePage'

vi.mock('../../components/ItemIcon', () => ({ ItemIcon: () => null }))
vi.mock('../../services/domain/vote.service', () => ({
  voteApi: {},
  staffVoteApi: {
    config: vi.fn(),
    saveSettings: vi.fn(),
    saveTopsite: vi.fn(),
    deleteTopsite: vi.fn(),
    testTopsite: vi.fn(),
    claims: vi.fn(),
  },
}))
vi.mock('react-hot-toast', () => ({ default: { success: vi.fn(), error: vi.fn() } }))

const site: StaffTopsite = {
  id: 'site-1',
  name: 'L2Topzone',
  provider: 'l2topzone',
  enabled: true,
  position: 1,
  cooldown_hours: 12,
  banner_url: '',
  vote_url: '',
  check_url: '',
  success_pattern: '',
  server_id: '123',
  username: '',
  has_api_key: false,
  rewards: [{ kind: 'item', item_id: 57, quantity: 1000, enchant: 0, name: 'Adena', chance: 100 }],
  missing: ['api_key'],
  stats: { today: 3, month: 40, total: 120 },
}

function config(overrides: Partial<StaffVoteConfig> = {}): StaffVoteConfig {
  return {
    settings: {
      enabled: true,
      delivery_mode: 'bag',
      ip_lock: true,
      check_timeout: 8,
      combo_enabled: false,
      combo_window_hours: 12,
      combo_rewards: [],
      ranking_enabled: true,
      ranking_size: 10,
    },
    topsites: [site],
    providers: [
      { code: 'l2jbrasil', name: 'Top L2JBrasil', homepage: 'https://top.l2jbrasil.com/', vote_url: 'https://top.l2jbrasil.com/index.php?a=in&u={username}&player_id={player_id}', check_url: '', requires: ['username'], identity: 'player_id' },
      { code: 'l2topzone', name: 'L2Topzone', homepage: 'https://l2topzone.com/', vote_url: '', check_url: 'https://api.l2topzone.com/v1/vote?token={api_key}&ip={ip}', requires: ['api_key', 'server_id'], identity: 'ip' },
      { code: 'custom', name: 'Custom', homepage: '', vote_url: '', check_url: '', requires: [], identity: 'ip' },
    ],
    totals: { today: 5, month: 61, total: 300 },
    ranking: [],
    ...overrides,
  }
}

function mount() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  render(
    <QueryClientProvider client={client}>
      <MemoryRouter><AdminVotePage /></MemoryRouter>
    </QueryClientProvider>,
  )
  return userEvent.setup()
}

beforeEach(() => {
  vi.resetAllMocks()
  vi.mocked(staffVoteApi.config).mockResolvedValue(config())
  vi.mocked(staffVoteApi.claims).mockResolvedValue({ results: [] })
})

afterEach(() => cleanup())

it('lista topsites com números, pendências e recompensas', async () => {
  mount()
  const card = await screen.findByRole('article')
  expect(within(card).getByRole('heading', { name: 'L2Topzone' })).toBeVisible()
  expect(within(card).getByText('12h')).toBeVisible()
  expect(within(card).getByText('120')).toBeVisible()
  expect(within(card).getByRole('note')).toHaveTextContent('chave de API')
  expect(screen.getByText('300')).toBeVisible()
})

it('cria um topsite a partir do catálogo e pede só os campos do provedor', async () => {
  vi.mocked(staffVoteApi.saveTopsite).mockResolvedValue(site)
  const user = mount()
  await user.click(await screen.findByRole('button', { name: /adicionar topsite/i }))
  const provider = screen.getByRole('combobox', { name: 'Topsite' })
  expect(provider).toHaveValue('l2jbrasil')
  expect(screen.getByRole('textbox', { name: 'Nome exibido' })).toHaveValue('Top L2JBrasil')
  expect(screen.queryByLabelText('Chave de API')).toBeNull()

  await user.selectOptions(provider, 'l2topzone')
  expect(screen.getByRole('textbox', { name: 'Nome exibido' })).toHaveValue('L2Topzone')
  await user.type(screen.getByLabelText('Chave de API'), 'secret')
  await user.type(screen.getByRole('textbox', { name: 'ID do servidor' }), '99')
  await user.click(screen.getByRole('button', { name: 'Salvar' }))

  await waitFor(() => expect(staffVoteApi.saveTopsite).toHaveBeenCalledTimes(1))
  const [payload, id] = vi.mocked(staffVoteApi.saveTopsite).mock.calls[0]
  expect(id).toBeUndefined()
  expect(payload).toMatchObject({ provider: 'l2topzone', name: 'L2Topzone', api_key: 'secret', server_id: '99', cooldown_hours: 12 })
  expect(toast.success).toHaveBeenCalledWith('Topsite salvo.')
  await waitFor(() => expect(screen.queryByRole('heading', { name: 'Novo topsite' })).toBeNull())
})

it('edita sem reenviar a chave quando o campo fica vazio', async () => {
  vi.mocked(staffVoteApi.config).mockResolvedValue(config({ topsites: [{ ...site, has_api_key: true, missing: [] }] }))
  vi.mocked(staffVoteApi.saveTopsite).mockResolvedValue(site)
  const user = mount()
  await user.click(await screen.findByRole('button', { name: 'Editar' }))
  expect(screen.getByLabelText('Chave de API')).toHaveAttribute('placeholder', 'Deixe vazio para manter a chave atual')
  await user.click(screen.getByRole('button', { name: 'Salvar' }))
  await waitFor(() => expect(staffVoteApi.saveTopsite).toHaveBeenCalledTimes(1))
  const [payload, id] = vi.mocked(staffVoteApi.saveTopsite).mock.calls[0]
  expect(id).toBe('site-1')
  expect(payload).not.toHaveProperty('api_key')
})

it('testa a API do topsite e mostra o diagnóstico', async () => {
  vi.mocked(staffVoteApi.testTopsite).mockResolvedValue({
    voted: true, detail: 'isVoted=true', status: 200, url: 'https://api.l2topzone.com/v1/vote?token=***&ip=1.2.3.4', body: '{"result":{"isVoted":true}}',
  })
  const user = mount()
  await user.type(await screen.findByLabelText('IP para testar'), ' 1.2.3.4 ')
  await user.click(screen.getByRole('button', { name: 'Testar API' }))
  expect(staffVoteApi.testTopsite).toHaveBeenCalledWith('site-1', '1.2.3.4')
  const status = await screen.findByRole('status')
  expect(status).toHaveTextContent('Voto confirmado')
  expect(status).toHaveTextContent('HTTP 200')
})

it('mostra o erro do teste sem derrubar a página', async () => {
  vi.mocked(staffVoteApi.testTopsite).mockRejectedValue(new ApiError('Topsite fora do ar.', 502, 'VOTE_CHECK_UNAVAILABLE'))
  const user = mount()
  await user.click(await screen.findByRole('button', { name: 'Testar API' }))
  expect(await screen.findByRole('alert')).toHaveTextContent('Topsite fora do ar.')
  expect(screen.getByRole('heading', { name: 'L2Topzone' })).toBeVisible()
})

it('salva os ajustes gerais', async () => {
  vi.mocked(staffVoteApi.saveSettings).mockImplementation(async (data) => data as never)
  const user = mount()
  await user.click(await screen.findByRole('tab', { name: /ajustes gerais/i }))
  await user.click(screen.getByRole('checkbox', { name: /bônus de combo/i }))
  expect(screen.getByRole('spinbutton', { name: 'Janela do combo (h)' })).toHaveValue(12)
  await user.selectOptions(screen.getByRole('combobox', { name: 'Entrega dos itens' }), 'character')
  await user.click(screen.getByRole('button', { name: 'Salvar' }))
  await waitFor(() => expect(staffVoteApi.saveSettings).toHaveBeenCalledTimes(1))
  expect(vi.mocked(staffVoteApi.saveSettings).mock.calls[0][0]).toMatchObject({ combo_enabled: true, delivery_mode: 'character', ip_lock: true })
  expect(toast.success).toHaveBeenCalledWith('Ajustes de votos salvos.')
})

it('busca resgates na auditoria', async () => {
  vi.mocked(staffVoteApi.claims).mockImplementation(async (q = '') => ({
    results: q
      ? [{ id: 'c1', kind: 'vote', topsite: 'L2Topzone', username: 'denky', ip: '10.0.0.1', delivered_to: 'bag', created_at: '2026-12-05T10:00:00Z', rewards: [{ kind: 'item', item_id: 57, quantity: 1000, enchant: 0, name: 'Adena' }] }]
      : [],
  }))
  const user = mount()
  await user.click(await screen.findByRole('tab', { name: /resgates/i }))
  expect(await screen.findByText('Nenhum resgate encontrado.')).toBeVisible()
  await user.type(screen.getByRole('textbox', { name: 'Buscar' }), 'denky')
  await user.click(screen.getByRole('button', { name: 'Buscar' }))
  expect(await screen.findByText('10.0.0.1')).toBeVisible()
  expect(staffVoteApi.claims).toHaveBeenLastCalledWith('denky')
  expect(screen.getByText('1000× Adena')).toBeVisible()
  expect(screen.getByText('Bag do painel')).toBeVisible()
})

it('mostra o erro quando a configuração não carrega', async () => {
  vi.mocked(staffVoteApi.config).mockRejectedValue(new ApiError('Sem permissão.', 403, 'FORBIDDEN'))
  mount()
  expect(await screen.findByText('Sem permissão.')).toBeVisible()
  expect(screen.queryByRole('tab')).toBeNull()
})
