// @vitest-environment jsdom
import { cleanup, render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import { ShopPage } from './ShopPage'
import { shopApi, walletApi } from '../services/api'
import { commerceApi } from '../services/api'

vi.mock('../components/ItemIcon', () => ({
  ItemIcon: ({ name, itemId }: { name?: string; itemId?: number }) => (
    <img alt={name || String(itemId)} data-testid="item-icon" />
  ),
}))
vi.mock('react-hot-toast', () => ({ default: { success: vi.fn() } }))
vi.mock('../services/domain/shop.service', () => ({ shopApi: { catalog: vi.fn(), addToCart: vi.fn(), updateCartItem: vi.fn(), removeCartItem: vi.fn() } }))
vi.mock('../services/domain/wallet.service', () => ({ walletApi: { me: vi.fn() } }))
vi.mock('../services/domain/commerce.service', () => ({ commerceApi: { packages: vi.fn(), quote: vi.fn(), purchases: vi.fn(), options: vi.fn(), packageQuantity: vi.fn(), checkout: vi.fn() } }))
const quote = { items: [{ id: 'line', kind: 'item', name: 'Sword', quantity: 1, unit_price: '10', line_total: '10', grants: [] }], subtotal: '10', discount: '0', total: '10', bonus_used: '0', balance_due: '10', promo_code: '', use_bonus: false }
beforeEach(() => {
  vi.resetAllMocks()
  vi.mocked(shopApi.catalog).mockResolvedValue([{ id: 'item', item_id: 57, name: 'Adena', price: '10', quantity: 1 }] as any)
  vi.mocked(commerceApi.packages).mockResolvedValue([{ id: 'pack', name: 'Starter', total_price: '20', active: true, contents: [{ item: 'item', item_id: 57, name: 'Adena', quantity: 1, grant_quantity: 2 }] }])
  vi.mocked(commerceApi.quote).mockResolvedValue(structuredClone(quote))
  vi.mocked(commerceApi.purchases).mockResolvedValue([])
  vi.mocked(walletApi.me).mockResolvedValue({ balance: '100', bonus_balance: '5' } as any)
})
afterEach(cleanup)
function mount(path = '/panel/shop') {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  render(<QueryClientProvider client={client}><MemoryRouter initialEntries={[path]}><ShopPage /></MemoryRouter></QueryClientProvider>)
  return userEvent.setup()
}

it('abre a aba indicada em ?tab= para preservar a seleção ao recarregar', async () => {
  mount('/panel/shop?tab=packages')
  expect(screen.getByRole('tab', { name: 'Pacotes' }).getAttribute('aria-selected')).toBe('true')
  expect(await screen.findByRole('button', { name: 'Adicionar pacote' })).toBeTruthy()
})

it('destaca o ícone do item ao lado do texto, fora da arte', async () => {
  mount()
  const heading = await screen.findByRole('heading', { name: 'Adena' })
  const product = heading.closest('.shop-product')
  expect(product?.querySelector('.shop-product-art img')).toBeNull()
  expect(product?.querySelector('.shop-product-icon img')).not.toBeNull()
  expect(product?.querySelector('.shop-product-footer > .btn')).not.toBeNull()
  expect(product?.querySelector('.shop-product-info .btn')).toBeNull()
})
it('adiciona o produto pelo UUID e atualiza carrinho', async () => {
  const user = mount()
  expect(screen.getByRole('heading', { name: 'Loja do servidor' })).toBeTruthy()
  expect(document.querySelector('.inventory-tabs.shop-tabs')).not.toBeNull()
  expect(screen.getByRole('link', { name: /Abrir carteira/ }).getAttribute('href')).toBe('/panel/wallet')
  await user.click(await screen.findByRole('button', { name: 'Adicionar' }))
  expect(shopApi.addToCart).toHaveBeenCalledWith('item')
  await waitFor(() => expect(vi.mocked(commerceApi.quote).mock.calls.length).toBeGreaterThan(1))
})
it('mostra os atributos da oferta no catálogo, no pacote e no carrinho', async () => {
  const delivery = { enchant: 12, modifiers: { augment_option_1: 6285, augment_option_2: 16285, element_fire: 300 } }
  vi.mocked(shopApi.catalog).mockResolvedValue([{
    id: 'item', item_id: 175, name: 'Sword', price: '10', quantity: 1, image_url: '/media/shop/sword.png', ...delivery,
  }])
  vi.mocked(commerceApi.packages).mockResolvedValue([{
    id: 'pack', name: 'Starter', total_price: '20', active: true,
    image_url: '/media/shop/kit.png',
    contents: [{ item: 'item', item_id: 175, name: 'Sword', quantity: 1, grant_quantity: 1, ...delivery }],
  }])
  vi.mocked(commerceApi.quote).mockResolvedValue({
    ...quote, items: [{ ...quote.items[0], grants: [{ item_id: 175, item_name: 'Sword', quantity: 1, ...delivery }] }],
  })
  const user = mount()
  const catalog = (await screen.findByRole('heading', { name: 'Sword' })).closest('article')!
  expect(within(catalog).getByText('Augmentado')).toBeTruthy()
  expect(within(catalog).getByTitle('Augment 6285/16285')).toBeTruthy()
  expect(catalog.querySelector('img.shop-product-art')?.getAttribute('src')).toBe('/media/shop/sword.png')
  expect(within(catalog).getByText('1 unidade')).toBeTruthy()
  expect(within(screen.getByRole('complementary')).getByText(/Fogo.*300/)).toBeTruthy()
  await user.click(screen.getByRole('tab', { name: 'Pacotes' }))
  const pack = (await screen.findByRole('heading', { name: 'Starter' })).closest('article')!
  expect(within(pack).getByText('Augmentado')).toBeTruthy()
  expect(pack.querySelector('img.shop-product-art')?.getAttribute('src')).toBe('/media/shop/kit.png')
})
it.each([['Diminuir Sword', 'remove'], ['Remover Sword', 'remove'], ['Aumentar Sword', 'update']])('controla quantidade: %s', async (label, action) => {
  const user = mount()
  await user.click(await screen.findByRole('button', { name: label }))
  if (action === 'remove') expect(shopApi.removeCartItem).toHaveBeenCalledWith('line')
  else expect(shopApi.updateCartItem).toHaveBeenCalledWith('line', 2)
})
it('seleciona pacote e preserva ID comercial', async () => {
  const user = mount()
  await user.click(screen.getByRole('tab', { name: 'Pacotes' }))
  await user.click(await screen.findByRole('button', { name: 'Adicionar pacote' }))
  expect(commerceApi.packageQuantity).toHaveBeenCalledWith('pack', 1)
})
it('usa ilustração esmaltada no pacote e no carrinho', async () => {
  const user = mount()
  await user.click(screen.getByRole('tab', { name: 'Pacotes' }))
  expect(await screen.findByText('Starter')).toBeTruthy()
  expect(document.querySelector('[data-enamel-icon="package"]')).not.toBeNull()
  expect(document.querySelector('[data-enamel-icon="cart"]')).not.toBeNull()
  expect(document.querySelector('[data-enamel-icon="package"]')?.classList.contains('enamel-glyph')).toBe(true)
})
it('aplica cupom e seleciona uso de bônus', async () => {
  const user = mount()
  await user.click(screen.getByText('Cupom e bônus'))
  await user.type(screen.getByLabelText('Cupom de desconto'), 'SAVE')
  await user.click(screen.getByRole('button', { name: 'Aplicar cupom' }))
  expect(commerceApi.options).toHaveBeenCalledWith({ promo_code: 'SAVE' })
  const checkbox = screen.getByRole('checkbox') as HTMLInputElement
  await waitFor(() => expect(checkbox.disabled).toBe(false))
  await user.click(checkbox)
  expect(commerceApi.options).toHaveBeenCalledWith({ use_bonus: true })
})
it('reutiliza chave após falha incerta e impede checkout simultâneo', async () => {
  let reject!: (error: Error) => void
  vi.mocked(commerceApi.checkout).mockReturnValueOnce(new Promise((_resolve, fail) => { reject = fail }))
  const user = mount()
  const button = await screen.findByRole('button', { name: 'Finalizar compra' }) as HTMLButtonElement
  await waitFor(() => expect(button.disabled).toBe(false))
  await user.click(button)
  await user.click(screen.getByRole('button', { name: 'Processando…' }))
  expect(commerceApi.checkout).toHaveBeenCalledTimes(1)
  const key = vi.mocked(commerceApi.checkout).mock.calls[0][0]
  expect(key).toMatch(/^[\da-f-]{36}$/)
  reject(new Error('Resposta perdida'))
  expect(await screen.findByRole('alert')).toHaveProperty('textContent', 'Resposta perdida')
  await waitFor(() => expect(button.disabled).toBe(false))
  await user.click(button)
  expect(commerceApi.checkout).toHaveBeenLastCalledWith(key)
})
it.each(['empty', 'insufficient'])('impede checkout com carrinho %s', async reason => {
  vi.mocked(commerceApi.quote).mockResolvedValue({ ...quote, items: reason === 'empty' ? [] : quote.items, balance_due: '101' })
  mount()
  await screen.findByText('Adena')
  expect((screen.getByRole('button', { name: 'Finalizar compra' }) as HTMLButtonElement).disabled).toBe(true)
})
it('mostra histórico vazio e falha ao carregar catálogo', async () => {
  vi.mocked(shopApi.catalog).mockRejectedValue(new Error('Catálogo indisponível'))
  const user = mount()
  expect(await screen.findByRole('alert')).toHaveProperty('textContent', 'Catálogo indisponível')
  await user.click(screen.getByRole('tab', { name: 'Minhas compras' }))
  expect(await screen.findByText('Nenhuma compra ainda')).toBeTruthy()
  expect(screen.getByText(/Suas compras aparecerão aqui/)).toBeTruthy()
})
it('mostra o recibo da compra e abre o detalhe no clique', async () => {
  vi.mocked(commerceApi.purchases).mockResolvedValue([{
    id: 'buy-1',
    total: '10',
    subtotal: '12',
    discount: '0',
    bonus_used: '2',
    promo_code: 'SAVE',
    created_at: '2026-09-01T16:28:00.000Z',
    items: [{
      id: 'line',
      kind: 'item',
      name: 'Adena',
      quantity: 1,
      unit_price: '10',
      line_total: '10',
      grants: [{ item_id: 57, item_name: 'Adena', quantity: 1000, enchant: 12, modifiers: { element_fire: 300 } }],
    }],
  }])
  const user = mount()
  await user.click(screen.getByRole('tab', { name: 'Minhas compras' }))
  const receipt = await screen.findByRole('button', { name: /Ver detalhes da compra/ })
  expect(receipt.querySelector('.shop-history-seal img')).not.toBeNull()
  expect(receipt.textContent).toContain('1 × Adena')
  expect(receipt.textContent).toContain('Cupom SAVE')
  expect(receipt.textContent).toContain('Bônus')
  expect(receipt.textContent).not.toContain('Desconto')
  expect(receipt.textContent).toContain('Ver detalhes')
  await user.click(receipt)
  const dialog = await screen.findByRole('dialog', { name: 'Detalhe da compra' })
  expect(dialog.textContent).toContain('Subtotal')
  expect(dialog.textContent).toContain('1000 × Adena')
  expect(within(dialog).getByText(/Fogo.*300/)).toBeTruthy()
  expect(dialog.textContent).toContain('SAVE')
  expect(dialog.textContent).toContain('Entregue na bag')
  await user.keyboard('{Escape}')
  expect(screen.queryByRole('dialog', { name: 'Detalhe da compra' })).toBeNull()
})
