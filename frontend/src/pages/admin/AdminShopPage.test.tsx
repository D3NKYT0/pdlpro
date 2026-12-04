// @vitest-environment jsdom
import '@testing-library/jest-dom/vitest'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { cleanup, render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, expect, it, vi } from 'vitest'
import { resetHttpClient, type ApiStaffShopItem } from '../../services/api'
import { AdminShopPage } from './AdminShopPage'

vi.mock('react-hot-toast', () => ({ default: { success: vi.fn(), error: vi.fn() } }))

const augment = ['augment_option_1', 'augment_option_2']
const weapon = { id: '175', name: 'Axe', category: 'WEAPON', grade: 'B', catalog_found: true }
const route = '/api/v1/staff/shop/'
const packagesRoute = '/api/v1/staff/commerce/packages/'
const quote = (value: unknown, status = 200) => Response.json(value, { status })

function mount({
  fields = augment,
  items = [],
  write = async () => quote({}),
  prices,
}: {
  fields?: string[]
  items?: ApiStaffShopItem[]
  write?: () => Promise<Response>
  prices?: () => Promise<Response>
} = {}) {
  const fetchMock = vi.fn(async (url: string, options: RequestInit) => {
    if (url === '/api/v1/customer/server/services/') {
      return prices?.() ?? quote({ catalog: { delivery_modifier_fields: fields } })
    }
    if (url === '/api/v1/public/items/catalog/') return quote({ items: [weapon], default_icon_url: '' })
    if (url === packagesRoute) return options.method ? quote({}, 201) : quote([])
    if (url.endsWith('/auth/csrf/')) return quote({ csrfToken: 'csrf' })
    if (url === route) return options.method ? write() : quote(items)
    throw new Error(url)
  })
  vi.stubGlobal('fetch', fetchMock)
  const client = new QueryClient({ defaultOptions: { queries: { retry: false, gcTime: 0 } } })
  render(<QueryClientProvider client={client}><MemoryRouter><AdminShopPage /></MemoryRouter></QueryClientProvider>)
  return {
    user: userEvent.setup(),
    writes: (path = route) => fetchMock.mock.calls.filter(([url, init]) => url === path && init.method),
  }
}

afterEach(() => {
  cleanup()
  resetHttpClient()
  vi.unstubAllGlobals()
})

it('configura e pré-visualiza uma arma H5 pelo formulário que grava os modificadores', async () => {
  let complete!: (response: Response) => void
  const { user, writes } = mount({
    fields: [...augment, 'element_fire', 'element_water', 'element_wind', 'element_earth', 'element_holy', 'element_dark'],
    write: () => new Promise((resolve) => { complete = resolve }),
  })
  const editor = screen.getByRole('group', { name: 'Características da entrega' })
  const fire = await within(editor).findByRole('spinbutton', { name: 'Fogo' })
  expect(within(editor).getByRole('spinbutton', { name: 'Trevas' })).toBeVisible()
  await user.type(screen.getByPlaceholderText('ID ou nome do item'), '175')
  await user.type(screen.getByRole('textbox', { name: 'Preço' }), '50')
  await user.type(within(editor).getByRole('spinbutton', { name: 'Enchant' }), '12')
  await user.type(within(editor).getByRole('spinbutton', { name: 'Opção de augment 1' }), '6285')
  await user.type(within(editor).getByRole('spinbutton', { name: 'Opção de augment 2' }), '16285')
  await user.type(fire, '300')
  expect(within(editor).getByTitle('Augment 6285/16285')).toBeVisible()
  expect(within(editor).getByText(/Fogo.*300/)).toBeVisible()

  const save = screen.getByRole('button', { name: 'Criar item' })
  await user.dblClick(save)
  expect(writes()).toHaveLength(1)
  const [, init] = writes()[0]
  expect(init.method).toBe('POST')
  expect(new Headers(init.headers).get('X-CSRFToken')).toBe('csrf')
  expect(JSON.parse(init.body as string)).toMatchObject({
    item_id: 175, enchant: 12, modifiers: { augment_option_1: 6285, augment_option_2: 16285, element_fire: 300 },
  })
  complete(quote({}))
  await waitFor(() => expect(fire).toHaveValue(null))
})

it('edita e limpa o augment Interlude sem exibir elementos', async () => {
  const { user, writes } = mount({ items: [{
    id: 'axe', item_id: 175, name: 'Axe', price: '50', quantity: 1, active: true,
    enchant: 12, modifiers: { augment_option_1: 6285, augment_option_2: 16285 },
  }] })
  await user.click(await screen.findByRole('button', { name: 'Editar' }))
  const first = await screen.findByRole('spinbutton', { name: 'Opção de augment 1' })
  const second = screen.getByRole('spinbutton', { name: 'Opção de augment 2' })
  expect(first).toHaveValue(6285)
  expect(screen.queryByRole('spinbutton', { name: 'Fogo' })).not.toBeInTheDocument()
  await user.clear(first)
  await user.clear(second)
  await user.click(screen.getByRole('button', { name: 'Atualizar item' }))
  expect(writes()).toHaveLength(1)
  expect(writes()[0][1].method).toBe('PUT')
  expect(JSON.parse(writes()[0][1].body as string)).toMatchObject({
    id: 'axe', enchant: 12, modifiers: { augment_option_1: 0, augment_option_2: 0 },
  })
})

it('envia uma imagem personalizada com os dados da oferta', async () => {
  const { user, writes } = mount()
  await user.type(await screen.findByPlaceholderText('ID ou nome do item'), '175')
  await user.type(screen.getByRole('textbox', { name: 'Preço' }), '50')
  const file = new File(['image'], 'espada.png', { type: 'image/png' })
  await user.upload(screen.getByLabelText(/Imagem da oferta/), file)
  expect(screen.getByText('espada.png')).toBeVisible()
  await user.click(screen.getByRole('button', { name: 'Criar item' }))
  await waitFor(() => expect(writes()).toHaveLength(1))
  const body = writes()[0][1].body as FormData
  expect(body.get('image')).toBe(file)
  expect(JSON.parse(String(body.get('data')))).toMatchObject({ item_id: 175, price: '50' })
})

it('permite desligar a venda avulsa do item e escolhê-lo em um pacote', async () => {
  const item = { id: 'axe', item_id: 175, name: 'Axe', price: '50', quantity: 1, active: true }
  const { user, writes } = mount({
    items: [item],
    write: async () => {
      item.active = false
      return quote(item)
    },
  })
  await user.click(await screen.findByRole('button', { name: 'Editar' }))
  await user.click(screen.getByRole('checkbox', { name: 'Vender avulso' }))
  await user.click(screen.getByRole('button', { name: 'Atualizar item' }))
  await waitFor(() => expect(writes()).toHaveLength(1))
  expect(JSON.parse(String(writes()[0][1].body))).toMatchObject({ id: 'axe', active: false })
  expect(await screen.findByRole('cell', { name: 'Só em pacotes' })).toBeVisible()

  await user.click(screen.getByRole('tab', { name: 'Pacotes' }))
  await user.click(screen.getByRole('button', { name: 'Novo pacote' }))
  await user.type(screen.getByRole('textbox', { name: 'Nome do pacote' }), 'Kit')
  await user.type(screen.getByRole('spinbutton', { name: /Preço/ }), '100')
  const option = screen.getByRole('option', { name: /Axe.*Só em pacotes/ })
  await user.selectOptions(screen.getByRole('combobox', { name: 'Item' }), option)
  await user.click(screen.getByRole('button', { name: 'Salvar pacote' }))
  await waitFor(() => expect(writes(packagesRoute)).toHaveLength(1))
  expect(JSON.parse(String(writes(packagesRoute)[0][1].body))).toMatchObject({
    name: 'Kit', active: true, items: [{ item: 'axe', quantity: 1 }],
  })
})

it('carrega a capacidade de entrega e oferece nova tentativa em caso de erro', async () => {
  let respond!: (response: Response) => void
  const prices = vi.fn()
    .mockImplementationOnce(() => new Promise<Response>((resolve) => { respond = resolve }))
    .mockResolvedValueOnce(quote({ catalog: { delivery_modifier_fields: [] } }))
  const { user } = mount({ prices })
  await waitFor(() => expect(prices).toHaveBeenCalledTimes(1))
  expect(screen.getByRole('spinbutton', { name: 'Enchant' })).toBeVisible()
  expect(screen.queryByRole('spinbutton', { name: 'Opção de augment 1' })).not.toBeInTheDocument()
  respond(quote({ message: 'Capacidade indisponível' }, 400))
  expect(await screen.findByRole('alert')).toHaveTextContent('Capacidade indisponível')
  await user.click(within(screen.getByRole('alert')).getByRole('button'))
  await waitFor(() => expect(screen.queryByRole('alert')).not.toBeInTheDocument())
})
