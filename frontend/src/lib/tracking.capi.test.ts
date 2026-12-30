// @vitest-environment jsdom
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import {
  initTracking,
  newEventId,
  parseMetaPixelIds,
  readCookie,
  resetTrackingForTesting,
  setMetaServerRelay,
  trackDownload,
  trackEngagement,
  trackEvent,
  trackInitiateCheckout,
  trackLogin,
  trackPageView,
  trackPurchase,
  trackRegistration,
  trackVote,
  type MetaServerEvent,
} from './tracking'
import * as cookieConsent from './cookieConsent'
import { ATTRIBUTION_STORAGE_KEY } from './attribution'

const FBP = 'fb.1.1700000000000.123456789'

function clearCookies() {
  for (const part of document.cookie.split(';')) {
    const name = part.split('=')[0]?.trim()
    if (name) document.cookie = `${name}=; path=/; max-age=0`
  }
}

describe('Meta Pixel + Conversions API (event_id compartilhado)', () => {
  let relay: ReturnType<typeof vi.fn<(event: MetaServerEvent) => void>>

  beforeEach(() => {
    resetTrackingForTesting()
    document.head.innerHTML = ''
    delete (window as any).fbq
    delete (window as any)._fbq
    delete (window as any).gtag
    delete (window as any).dataLayer
    delete (window as any).ttq
    sessionStorage.clear()
    localStorage.clear()
    clearCookies()
    vi.spyOn(cookieConsent, 'hasAnalyticsConsent').mockReturnValue(true)
    vi.spyOn(cookieConsent, 'hasMarketingConsent').mockReturnValue(true)
    initTracking({ VITE_META_PIXEL_ID: '123456789012345' })
    window.fbq = vi.fn()
    relay = vi.fn()
    setMetaServerRelay(relay)
  })

  afterEach(() => {
    vi.restoreAllMocks()
    resetTrackingForTesting()
    sessionStorage.clear()
    localStorage.clear()
    clearCookies()
    window.history.replaceState(null, '', '/')
  })

  it('sends the same event_id to the Pixel and to the server, with Pixel cookies and a clean URL', () => {
    document.cookie = `_fbp=${FBP}; path=/`
    sessionStorage.setItem(
      ATTRIBUTION_STORAGE_KEY,
      JSON.stringify({ first: null, last: { fbclid: 'IwAR_ad1', captured_at: '2026-12-01T00:00:00.000Z' } }),
    )

    trackPageView('/downloads?utm_source=instagram', 'Downloads')

    const [, , , options] = (window.fbq as any).mock.calls.find((call: unknown[]) => call[1] === 'PageView')
    expect(relay).toHaveBeenCalledTimes(1)
    const event = relay.mock.calls[0][0]
    expect(event).toMatchObject({
      event_name: 'PageView',
      event_id: options.eventID,
      marketing_consent: true,
      event_source_url: `${window.location.origin}/downloads`,
      fbp: FBP,
      fbclid: 'IwAR_ad1',
    })
    expect(event.event_id).toMatch(/^pv\./)
  })

  it('relays registration, login, checkout, download and vote with their Meta names', () => {
    trackRegistration('email')
    trackLogin('password')
    trackInitiateCheckout(25, 'BRL')
    trackDownload('Client completo', 'Cliente')
    trackVote('L2Top')

    expect(relay.mock.calls.map(([event]) => event.event_name)).toEqual([
      'CompleteRegistration',
      'Login',
      'InitiateCheckout',
      'DownloadClient',
      'Vote',
    ])
    expect(relay.mock.calls[3][0].custom_data).toEqual({ content_name: 'Client completo', content_category: 'Cliente' })
    expect(window.fbq).toHaveBeenCalledWith(
      'trackCustom',
      'DownloadClient',
      { content_name: 'Client completo', content_category: 'Cliente' },
      { eventID: relay.mock.calls[3][0].event_id },
    )
    expect(window.fbq).toHaveBeenCalledWith('trackCustom', 'Login', { method: 'password' }, expect.anything())
  })

  it('does not relay purchases (the server sends them on payment approval) nor free-form events', () => {
    trackPurchase({ transactionId: 'order-1', amount: 10, currency: 'BRL' })
    trackEvent('quest_claim', { quest: 1 })

    expect(window.fbq).toHaveBeenCalledWith('track', 'Purchase', expect.anything(), { eventID: 'purchase.order-1' })
    expect(relay).not.toHaveBeenCalled()
  })

  it('sends engagement events to every pixel and to the server with the same event_id', () => {
    expect(trackEngagement('Engaged60s', { engaged_seconds: 60, page_count: 2 })).toBe(true)

    const event = relay.mock.calls[0][0]
    expect(event.event_name).toBe('Engaged60s')
    expect(event.event_id).toMatch(/^eng\./)
    expect(event.custom_data).toEqual({ engaged_seconds: 60, page_count: 2 })
    expect(window.fbq).toHaveBeenCalledWith(
      'trackCustom',
      'Engaged60s',
      { engaged_seconds: 60, page_count: 2 },
      { eventID: event.event_id },
    )
  })

  it('reports engagement as not sent without consent, so it is retried later', () => {
    vi.spyOn(cookieConsent, 'hasMarketingConsent').mockReturnValue(false)

    expect(trackEngagement('Engaged30s', { engaged_seconds: 30, page_count: 1 })).toBe(false)
    expect(window.fbq).not.toHaveBeenCalled()
    expect(relay).not.toHaveBeenCalled()
  })

  it('sends nothing to Meta or to the server without marketing consent', () => {
    vi.spyOn(cookieConsent, 'hasMarketingConsent').mockReturnValue(false)

    trackPageView('/home')
    trackRegistration('email')
    trackDownload('Client')

    expect(window.fbq).not.toHaveBeenCalled()
    expect(relay).not.toHaveBeenCalled()
  })

  it('sends nothing when the Pixel is not configured', () => {
    resetTrackingForTesting()
    initTracking({ VITE_GTAG_ID: 'G-ONLY' })
    setMetaServerRelay(relay)

    trackVote('L2Top')

    expect(relay).not.toHaveBeenCalled()
  })

  it('keeps tracking when the server relay throws', () => {
    setMetaServerRelay(() => {
      throw new Error('offline')
    })

    expect(() => trackDownload('Client')).not.toThrow()
    expect(window.fbq).toHaveBeenCalled()
  })

  it('generates unique prefixed event ids and reads cookies safely', () => {
    const a = newEventId('dl')
    const b = newEventId('dl')
    expect(a).toMatch(/^dl\.[\w-]{8,}$/)
    expect(a).not.toBe(b)
    document.cookie = '_fbc=fb.1.1700000000000.Abc; path=/'
    expect(readCookie('_fbc')).toBe('fb.1.1700000000000.Abc')
    expect(readCookie('_missing')).toBe('')
  })

  it('parses several pixel ids without duplicates', () => {
    expect(parseMetaPixelIds(' 111111111111111, 222222222222222;111111111111111\n<script>')).toEqual([
      '111111111111111',
      '222222222222222',
    ])
    expect(parseMetaPixelIds(undefined)).toEqual([])
  })

  it('initializes every configured pixel once and fires one event to all of them', () => {
    resetTrackingForTesting()
    delete (window as any).fbq
    initTracking({ VITE_META_PIXEL_ID: '111111111111111,222222222222222' })
    const fbq = window.fbq as any
    const queued = () => (fbq.queue as unknown[][]).map((args) => Array.from(args))
    setMetaServerRelay(relay)

    expect(queued().filter((args) => args[0] === 'init')).toEqual([
      ['init', '111111111111111'],
      ['init', '222222222222222'],
    ])

    trackDownload('Client')
    const downloads = queued().filter((args) => args[1] === 'DownloadClient')
    expect(downloads).toHaveLength(1)
    expect(relay).toHaveBeenCalledTimes(1)
    expect(relay.mock.calls[0][0].event_id).toBe((downloads[0][3] as { eventID: string }).eventID)

    // Reconfigurar com um pixel a mais inicia só o novo.
    initTracking({ VITE_META_PIXEL_ID: '111111111111111,222222222222222,333333333333333' })
    expect(queued().filter((args) => args[0] === 'init').map((args) => args[1])).toEqual([
      '111111111111111',
      '222222222222222',
      '333333333333333',
    ])
  })
})
