/** Contrato HTTP do rastreamento: rota, verbo, payload e envio resistente à troca de página. */
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { request } from '../infra/http'
import { trackingApi } from './tracking.service'

vi.mock('../infra/http', () => ({ request: vi.fn() }))
const send = vi.mocked(request)
beforeEach(() => { send.mockReset() })

describe('tracking.service', () => {
  it('posts the Meta event with keepalive to the public endpoint', async () => {
    send.mockResolvedValue({ queued: true, reason: '', event_id: 'pv.12345678' })
    const event = { event_name: 'PageView', event_id: 'pv.12345678', marketing_consent: true as const, event_source_url: 'https://x/' }

    expect(await trackingApi.sendMetaEvent(event)).toEqual({ queued: true, reason: '', event_id: 'pv.12345678' })
    const [path, options] = send.mock.calls[0]
    expect(path).toBe('/public/tracking/meta/events/')
    expect(options?.method).toBe('POST')
    expect(options?.keepalive).toBe(true)
    expect(JSON.parse(String(options?.body))).toEqual(event)
  })

  it('posts the marketing state of the logged player', async () => {
    send.mockResolvedValue({ marketing_consent: false, first_touch: null, last_touch: null })
    await trackingApi.syncState({ marketing_consent: false })
    const [path, options] = send.mock.calls[0]
    expect(path).toBe('/customer/tracking/state/')
    expect(options?.method).toBe('POST')
    expect(JSON.parse(String(options?.body))).toEqual({ marketing_consent: false })
  })

  it('propagates failures to the caller', async () => {
    const error = new Error('NETWORK_ERROR')
    send.mockRejectedValue(error)
    await expect(trackingApi.syncState({ marketing_consent: true })).rejects.toBe(error)
  })
})
