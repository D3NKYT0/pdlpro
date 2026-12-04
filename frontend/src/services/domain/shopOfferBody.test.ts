import { afterEach, expect, it, vi } from 'vitest'
import { resetHttpClient } from '../infra/http'
import { commerceApi } from './commerce.service'
import { staffApi } from './staff.service'

afterEach(() => {
  resetHttpClient()
  vi.unstubAllGlobals()
})

it('envia o arquivo do pacote e permite remover a imagem do item com JSON', async () => {
  const fetchMock = vi.fn(async (url: string, _init: RequestInit) => Response.json(url.endsWith('/csrf/') ? { csrfToken: 'csrf' } : {}))
  vi.stubGlobal('fetch', fetchMock)
  const file = new File(['banner'], 'kit.png', { type: 'image/png' })
  await commerceApi.save('packages', { name: 'Kit', image: file }, 'package-id')
  await staffApi.saveShopItem({ id: 'item-id', image: null })

  const packageCall = fetchMock.mock.calls.find(([url]) => url.endsWith('/packages/package-id/'))?.[1]
  expect(packageCall?.method).toBe('PATCH')
  expect((packageCall?.body as FormData).get('image')).toBe(file)
  expect((packageCall?.body as FormData).get('data')).toBe('{"name":"Kit"}')
  const itemCall = fetchMock.mock.calls.find(([url]) => url.endsWith('/staff/shop/'))?.[1]
  expect(itemCall?.method).toBe('PUT')
  expect(JSON.parse(itemCall!.body as string)).toEqual({ id: 'item-id', image: null })
})
