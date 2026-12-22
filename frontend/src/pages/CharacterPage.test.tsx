// @vitest-environment jsdom
import { ResourceControlsProvider } from '../contexts/ResourceControlsContext'
import '@testing-library/jest-dom/vitest'
import { cleanup, render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import toast from 'react-hot-toast'
import { ApiError, inventoryApi, lineageApi } from '../services/api'
import { CharacterPage } from './CharacterPage'

vi.mock('../services/api', async (importOriginal) => {
  const actual = await importOriginal<typeof import('../services/api')>()
  return {
    ...actual,
    lineageApi: {
      characters: vi.fn(),
      servicePrices: vi.fn(),
      changeNickname: vi.fn(),
      changeSex: vi.fn(),
      unstuck: vi.fn(),
      teleport: vi.fn(),
      changeAppearance: vi.fn(),
      clearKarma: vi.fn(),
      clearPk: vi.fn(),
      characterSkills: vi.fn(),
    },
    inventoryApi: { equipment: vi.fn(), gameItems: vi.fn() },
    programsApi: { ...actual.programsApi, resources: vi.fn(async () => []) },
  }
})
vi.mock('react-hot-toast', () => ({ default: { success: vi.fn(), error: vi.fn() } }))
const character = {
  char_id: 7,
  name: 'Hero',
  level: 80,
  online: false,
  sex: 0,
  pvp: 12,
  pk: 1,
  class_id: 0,
  title: 'THEONE',
  clan_name: 'Guild',
  is_clan_leader: false,
  karma: 0,
  adena: 2_500_000,
  online_time: 90000,
  last_access: 1_700_000_000_000,
  clan_id: 7,
  ally_id: 3,
  ally_name: 'Alliance',
  clan_crest_base64: '',
  ally_crest_base64: '',
}
let query: QueryClient
beforeEach(() => {
  vi.resetAllMocks()
  vi.mocked(lineageApi.characters).mockResolvedValue([character])
  vi.mocked(lineageApi.servicePrices).mockResolvedValue({ CHANGE_NICKNAME: '10', CHANGE_SEX: '10', UNSTUCK: '0', LINK_SLOT: '10' })
  vi.mocked(inventoryApi.equipment).mockResolvedValue([])
  vi.mocked(inventoryApi.gameItems).mockResolvedValue([])
  vi.mocked(lineageApi.characterSkills).mockResolvedValue([])
})
afterEach(() => { cleanup(); query?.clear(); vi.restoreAllMocks() })
function mount(disabled: string[] = []) {
  query = new QueryClient({ defaultOptions: { queries: { retry: false }, mutations: { retry: false } } })
  if (disabled.length) query.setQueryData(['resources'], disabled.map(code => ({ code, enabled: false })))
  const page = disabled.length ? <ResourceControlsProvider><CharacterPage /></ResourceControlsProvider> : <CharacterPage />
  render(<MemoryRouter initialEntries={['/character/hero/7']}><QueryClientProvider client={query}><Routes><Route path="/character/:login/:charId" element={page} /></Routes></QueryClientProvider></MemoryRouter>)
  return userEvent.setup()
}
it.each(['nickname', 'sex'] as const)('serializa %s, preserva chave após erro e apresenta sucesso', async service => {
  const send = vi.mocked(service === 'nickname' ? lineageApi.changeNickname : lineageApi.changeSex)
  let reject!: (reason: unknown) => void
  send.mockImplementationOnce(() => new Promise((_resolve, fail) => { reject = fail }))
  const user = mount()
  expect(await screen.findByRole('heading', { name: 'Hero', level: 1 })).toBeVisible()
  expect(screen.getAllByText(/10 moedas/).length).toBeGreaterThan(0)
  if (service === 'nickname') await user.type(screen.getByLabelText('Novo nickname'), 'NewHero')
  else await user.selectOptions(screen.getByLabelText('Novo sexo'), 'F')
  await user.dblClick(screen.getByRole('button', { name: service === 'nickname' ? 'Alterar nickname' : 'Alterar sexo' }))
  expect(send).toHaveBeenCalledTimes(1)
  const key = send.mock.calls[0][3]
  expect(key).toMatch(/^[a-f0-9-]{36}$/)
  expect(screen.getByRole('button', { name: service === 'nickname' ? 'Alterar sexo' : 'Alterar nickname' })).toBeDisabled()
  reject(new ApiError('Saldo reservado; solicite conferência', 409, 'CONFLICT'))
  await waitFor(() => expect(toast.error).toHaveBeenCalledWith('Saldo reservado; solicite conferência'))
  send.mockResolvedValueOnce({ ok: true })
  await user.click(screen.getByRole('button', { name: service === 'nickname' ? 'Alterar nickname' : 'Alterar sexo' }))
  await waitFor(() => expect(toast.success).toHaveBeenCalled())
  expect(send.mock.calls[1][3]).toBe(key)
}, 15_000)
it('mostra paperdoll com slots L2 e item equipado', async () => {
  vi.mocked(inventoryApi.equipment).mockResolvedValue([
    { item_id: 2416, name: 'Blue Wolf Helmet', quantity: 1, enchant: 5, tradeable: true, slot: 6 },
    { item_id: 175, name: 'Art of Battle Axe', quantity: 1, enchant: 6, tradeable: true, slot: 7 },
  ])
  mount()
  expect(await screen.findByLabelText('Equipamentos atuais do personagem')).toBeVisible()
  expect(screen.getByLabelText('Elmo: Blue Wolf Helmet +5')).toBeVisible()
  expect(screen.getByLabelText('Arma: Art of Battle Axe +6')).toBeVisible()
  expect(screen.getByLabelText('Capa: vazio')).toBeVisible()
  expect(screen.getByLabelText('Cinto: vazio')).toBeVisible()
  expect(screen.getByText('+5')).toBeVisible()
  expect(screen.getByText('+6')).toBeVisible()
})
it('mostra ficha com adena compacta, clã, aliança e tempo online', async () => {
  mount()
  expect(await screen.findByText('Guild')).toBeVisible()
  expect(screen.getAllByRole('img', { name: 'Retrato de Hero' })[0]).toHaveAttribute('src', '/theme/avatars/human-m.png')
  expect(screen.getByText('Alliance')).toBeVisible()
  expect(screen.getByText('2,5KK')).toBeVisible()
  expect(screen.getByText('1d 1h')).toBeVisible()
  expect(screen.getByText('THEONE')).toBeVisible()
})
it('usa a mesma célula quadrada no inventário e nas skills', async () => {
  vi.mocked(inventoryApi.gameItems).mockResolvedValue([
    { item_id: 57, name: 'Adena', quantity: 100, enchant: 0, tradeable: true, location: 'INVENTORY' },
  ])
  vi.mocked(lineageApi.characterSkills).mockResolvedValue([
    {
      skill_id: 1,
      level: 37,
      class_index: 0,
      name: 'Triple Slash',
      icon_url: '/skill-icons/1.png',
      operate: 'active',
      kind: 'attack',
      group: 'physical',
      skill_type: 'PDAM',
      enchant: 15,
      enchant_route: 1,
      enchant_max: 30,
      enchantable: true,
    },
  ])
  mount()
  const bagSlot = await screen.findByLabelText('Adena · sem encanto · qtd 100')
  const skillSlot = await screen.findByLabelText('Triple Slash · Nv. 37 · +15')
  expect(bagSlot).toHaveClass('character-bag-slot')
  expect(skillSlot).toHaveClass('character-bag-slot')
  expect(bagSlot.closest('.character-bag-grid')).not.toHaveAttribute('style')
  expect(skillSlot.closest('.character-bag-grid')).not.toHaveAttribute('style')
  expect(bagSlot.querySelector('.l2-item-icon')).toHaveStyle({ width: '32px', height: '32px' })
  expect(skillSlot.querySelector('.l2-skill-icon')).toHaveStyle({ width: '32px', height: '32px' })
})
it('mostra inventário e warehouse em abas com grade', async () => {
  vi.mocked(inventoryApi.gameItems).mockResolvedValue([
    { item_id: 57, name: 'Adena', quantity: 100, enchant: 0, tradeable: true, location: 'INVENTORY' },
    { item_id: 6673, name: 'Festival Adena', quantity: 5, enchant: 0, tradeable: true, location: 'WAREHOUSE' },
  ])
  const user = mount()
  expect(await screen.findByLabelText('Grade do inventário')).toBeVisible()
  expect(screen.getByLabelText('Adena · sem encanto · qtd 100')).toBeVisible()
  await user.click(screen.getByRole('tab', { name: /Warehouse/i }))
  expect(screen.getByLabelText('Grade do warehouse')).toBeVisible()
  expect(screen.getByLabelText('Festival Adena · sem encanto · qtd 5')).toBeVisible()
})
it('abre modal com detalhes ao clicar no item do inventário', async () => {
  vi.mocked(inventoryApi.gameItems).mockResolvedValue([
    { item_id: 57, name: 'Adena', quantity: 100, enchant: 0, tradeable: true, location: 'INVENTORY' },
  ])
  const user = mount()
  await user.click(await screen.findByLabelText('Adena · sem encanto · qtd 100'))
  const dialog = screen.getByRole('dialog', { name: 'Adena' })
  expect(dialog).toBeVisible()
  expect(dialog).toHaveTextContent('ID')
  expect(dialog).toHaveTextContent('57')
  expect(dialog).toHaveTextContent('Quantidade')
  expect(dialog).toHaveTextContent('100')
  await user.click(screen.getAllByRole('button', { name: 'Fechar' })[1])
  expect(screen.queryByRole('dialog', { name: 'Adena' })).not.toBeInTheDocument()
})
it('abre modal ao clicar em item equipado', async () => {
  vi.mocked(inventoryApi.equipment).mockResolvedValue([
    { item_id: 2416, name: 'Blue Wolf Helmet', quantity: 1, enchant: 5, tradeable: true, slot: 6 },
  ])
  const user = mount()
  await user.click(await screen.findByLabelText('Elmo: Blue Wolf Helmet +5'))
  const dialog = screen.getByRole('dialog', { name: 'Blue Wolf Helmet +5' })
  expect(dialog).toBeVisible()
  expect(dialog).toHaveTextContent('Elmo')
  expect(dialog).toHaveTextContent('Equipado')
})
it('mostra a janela L2 de skills com pastas e abas Active/Passive', async () => {
  vi.mocked(lineageApi.characterSkills).mockResolvedValue([
    {
      skill_id: 1,
      level: 37,
      class_index: 0,
      name: 'Triple Slash',
      icon_url: '/skill-icons/1.png',
      operate: 'active',
      kind: 'attack',
      group: 'physical',
      skill_type: 'PDAM',
      enchant: 15,
      enchant_route: 1,
      enchant_max: 30,
      enchantable: true,
    },
    {
      skill_id: 4,
      level: 2,
      class_index: 0,
      name: 'Dash',
      icon_url: '/skill-icons/4.png',
      operate: 'active',
      kind: 'buff',
      group: 'reinforcement',
      skill_type: 'BUFF',
      enchant: 0,
      enchant_route: 0,
      enchant_max: 30,
      enchantable: true,
    },
    {
      skill_id: 141,
      level: 3,
      class_index: 0,
      name: 'Weapon Mastery',
      icon_url: '/skill-icons/141.png',
      operate: 'passive',
      kind: 'buff',
      group: 'physical',
      skill_type: 'BUFF',
      enchant: 0,
      enchant_route: 0,
      enchant_max: 0,
      enchantable: false,
    },
  ])
  const user = mount()
  expect(await screen.findByRole('button', { name: 'Skills físicas' })).toBeVisible()
  expect(screen.getByRole('button', { name: 'Skills de reforço' })).toBeVisible()
  expect(screen.getByLabelText('Triple Slash · Nv. 37 · +15')).toBeVisible()
  expect(screen.getByRole('img', { name: 'Triple Slash' })).toHaveAttribute('src', '/skill-icons/1.png')
  expect(screen.getByLabelText('Dash · Nv. 2')).toBeVisible()
  expect(screen.queryByLabelText('Weapon Mastery · Nv. 3')).not.toBeInTheDocument()
  await user.click(screen.getByRole('tab', { name: 'Passivas' }))
  expect(screen.queryByLabelText('Triple Slash · Nv. 37 · +15')).not.toBeInTheDocument()
  expect(screen.getByLabelText('Weapon Mastery · Nv. 3')).toBeVisible()
  await user.click(screen.getByRole('tab', { name: 'Ativas' }))
  await user.click(screen.getByRole('button', { name: 'Skills físicas' }))
  expect(screen.queryByLabelText('Triple Slash · Nv. 37 · +15')).not.toBeInTheDocument()
  expect(screen.getByLabelText('Dash · Nv. 2')).toBeVisible()
  await user.click(screen.getByRole('button', { name: 'Skills físicas' }))
  await user.click(screen.getByLabelText('Triple Slash · Nv. 37 · +15'))
  const dialog = screen.getByRole('dialog', { name: 'Triple Slash' })
  expect(dialog).toBeVisible()
  expect(dialog).toHaveTextContent('ID')
  expect(dialog).toHaveTextContent('1')
  expect(dialog).toHaveTextContent('Nível')
  expect(dialog).toHaveTextContent('37')
  expect(dialog).toHaveTextContent('Encanto')
  expect(dialog).toHaveTextContent('+15 / +30')
  expect(dialog).toHaveTextContent('Ativa')
  expect(dialog).toHaveTextContent('Skills físicas')
})
it('mostra carregamento sem permitir serviço', () => {
  vi.mocked(lineageApi.characters).mockImplementation(() => new Promise(() => {}))
  mount()
  expect(screen.getByText('Carregando personagem...')).toBeVisible()
  expect(screen.queryByRole('button', { name: 'Alterar nickname' })).not.toBeInTheDocument()
})
it('oferece teleporte, visual e limpeza quando o catálogo está disponível', async () => {
  vi.mocked(lineageApi.servicePrices).mockResolvedValue({
    CHANGE_NICKNAME: '10',
    CHANGE_SEX: '10',
    UNSTUCK: '0',
    LINK_SLOT: '10',
    TELEPORT: '5',
    APPEARANCE: '5',
    CLEAR_KARMA: '15',
    CLEAR_PK: '20',
    available: ['TELEPORT', 'APPEARANCE', 'CLEAR_KARMA', 'CLEAR_PK'],
    catalog: {
      towns: [{ id: 'giran', x: 83400, y: 147943, z: -3404 }],
      appearance: {
        hair_style_max_male: 4,
        hair_style_max_female: 6,
        hair_color_max: 3,
        face_max: 2,
      },
    },
  })
  vi.mocked(lineageApi.teleport).mockResolvedValue({ ok: true })
  const user = mount()
  expect(await screen.findByRole('heading', { name: 'Teleporte para vila' })).toBeVisible()
  expect(screen.getByRole('heading', { name: 'Visual' })).toBeVisible()
  expect(screen.getByRole('button', { name: 'Limpar karma' })).toBeEnabled()
  expect(screen.getByRole('button', { name: 'Limpar PK' })).toBeEnabled()
  expect(screen.getByRole('link', { name: 'Lojas do jogo' })).toHaveAttribute('href', '/stores')
  await user.selectOptions(screen.getByLabelText('Destino'), 'giran')
  await user.click(screen.getByRole('button', { name: 'Teleportar' }))
  await waitFor(() => expect(lineageApi.teleport).toHaveBeenCalledTimes(1))
  const [login, charId, town, key] = vi.mocked(lineageApi.teleport).mock.calls[0]
  expect(login).toBe('hero')
  expect(charId).toBe(7)
  expect(town).toBe('giran')
  expect(key).toMatch(/^[a-f0-9-]{36}$/)
  expect(toast.success).toHaveBeenCalledWith('Personagem teleportado')
})
it('oculta serviços da taverna quando o gateway não os publica', async () => {
  mount()
  expect(await screen.findByRole('heading', { name: 'Hero', level: 1 })).toBeVisible()
  expect(screen.queryByRole('heading', { name: 'Teleporte para vila' })).not.toBeInTheDocument()
  expect(screen.queryByRole('button', { name: 'Limpar karma' })).not.toBeInTheDocument()
})
it.each(['empty', 'error', 'online'] as const)('trata estado %s', async state => {
  if (state === 'empty') vi.mocked(lineageApi.characters).mockResolvedValue([])
  if (state === 'error') vi.mocked(lineageApi.characters).mockRejectedValue(new ApiError('Sem acesso', 403, 'DENIED'))
  if (state === 'online') vi.mocked(lineageApi.characters).mockResolvedValue([{ ...character, online: true }])
  mount()
  if (state === 'empty') expect(await screen.findByText('Personagem não encontrado')).toBeVisible()
  if (state === 'error') expect(await screen.findByText('Sem acesso')).toBeVisible()
  if (state === 'online') expect(await screen.findByRole('button', { name: 'Alterar nickname' })).toBeDisabled()
})

it('oculta o cartão inteiro de nickname e as skills, mantendo alteração de sexo', async () => {
  mount(['accounts-nickname', 'accounts-skills'])
  expect(await screen.findByRole('heading', { name: 'Hero', level: 1 })).toBeVisible()
  expect(screen.queryByRole('heading', { name: 'Alterar nickname' })).not.toBeInTheDocument()
  expect(screen.queryByRole('button', { name: 'Alterar nickname' })).not.toBeInTheDocument()
  expect(screen.queryByText(/2 a 16 letras/)).not.toBeInTheDocument()
  expect(screen.getByRole('heading', { name: 'Alterar sexo' })).toBeVisible()
  expect(screen.getByRole('button', { name: 'Alterar sexo' })).toBeVisible()
  expect(screen.getByRole('heading', { name: 'Destravar' })).toBeVisible()
  expect(lineageApi.characterSkills).not.toHaveBeenCalled()
})
it.each([
  ['accounts-sex', 'Alterar sexo', 'Troca permanente'],
  ['accounts-unstuck', 'Destravar', 'lugar inacessível'],
] as const)('oculta o cartão inteiro ao desativar %s', async (code, title, hint) => {
  mount([code])
  expect(await screen.findByRole('heading', { name: 'Hero', level: 1 })).toBeVisible()
  expect(screen.queryByRole('heading', { name: title })).not.toBeInTheDocument()
  expect(screen.queryByText(new RegExp(hint))).not.toBeInTheDocument()
  expect(screen.getByRole('heading', { name: 'Alterar nickname' })).toBeVisible()
})

it.each([
  ['CHANGE_NICKNAME', 'Alterar nickname', 'Alterar sexo'],
  ['CHANGE_SEX', 'Alterar sexo', 'Alterar nickname'],
] as const)('oculta %s quando a equipe desativa o serviço', async (code, hidden, kept) => {
  const available = ['CHANGE_NICKNAME', 'CHANGE_SEX', 'UNSTUCK', 'LINK_SLOT'].filter((item) => item !== code)
  vi.mocked(lineageApi.servicePrices).mockResolvedValue({ CHANGE_NICKNAME: '10', CHANGE_SEX: '10', UNSTUCK: '0', LINK_SLOT: '10', available })
  mount()
  expect(await screen.findByRole('heading', { name: 'Hero', level: 1 })).toBeVisible()
  await waitFor(() => expect(screen.queryByRole('heading', { name: hidden })).not.toBeInTheDocument())
  expect(screen.queryByRole('button', { name: hidden })).not.toBeInTheDocument()
  expect(screen.getByRole('heading', { name: kept })).toBeVisible()
})

it('esconde equipamentos e bag sem consultar o inventário quando o módulo está desligado', async () => {
  mount(['inventory'])
  expect(await screen.findByRole('heading', { name: 'Hero', level: 1 })).toBeVisible()
  expect(screen.queryByRole('heading', { name: 'Itens equipados' })).not.toBeInTheDocument()
  expect(inventoryApi.equipment).not.toHaveBeenCalled()
  expect(inventoryApi.gameItems).not.toHaveBeenCalled()
  expect(screen.queryByRole('link', { name: 'Inventário' })).not.toBeInTheDocument()
  expect(screen.getByRole('link', { name: 'Marketplace' })).toBeVisible()
})
it('atalhos seguem os módulos ativos e somem quando todos estão desligados', async () => {
  mount(['marketplace', 'game-stores'])
  expect(await screen.findByRole('link', { name: 'Inventário' })).toBeVisible()
  expect(screen.queryByRole('link', { name: 'Marketplace' })).not.toBeInTheDocument()
  expect(screen.queryByRole('link', { name: 'Lojas do jogo' })).not.toBeInTheDocument()
  cleanup()
  mount(['inventory', 'marketplace', 'game-stores'])
  expect(await screen.findByRole('heading', { name: 'Hero', level: 1 })).toBeVisible()
  expect(screen.queryByRole('heading', { name: 'Atalhos' })).not.toBeInTheDocument()
})
