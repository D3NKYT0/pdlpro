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
import { ATTRIBUTION_STORAGE_KEY, captureAttribution } from './attribution'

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

    const [kind, pixelId, , , options] = (window.fbq as any).mock.calls.find((call: unknown[]) => call[2] === 'PageView')
    expect([kind, pixelId]).toEqual(['trackSingle', '123456789012345'])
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
      'trackSingleCustom', expect.any(String),
      'DownloadClient',
      { content_name: 'Client completo', content_category: 'Cliente' },
      { eventID: relay.mock.calls[3][0].event_id },
    )
    expect(window.fbq).toHaveBeenCalledWith('trackSingleCustom', expect.any(String), 'Login', { method: 'password' }, expect.anything())
  })

  it('does not relay purchases (the server sends them on payment approval) nor free-form events', () => {
    trackPurchase({ transactionId: 'order-1', amount: 10, currency: 'BRL' })
    trackEvent('quest_claim', { quest: 1 })

    expect(window.fbq).toHaveBeenCalledWith('trackSingle', expect.any(String), 'Purchase', expect.anything(), { eventID: 'purchase.order-1' })
    expect(relay).not.toHaveBeenCalled()
  })

  it('sends engagement events to every pixel and to the server with the same event_id', () => {
    expect(trackEngagement('Engaged60s', { engaged_seconds: 60, page_count: 2 })).toBe(true)

    const event = relay.mock.calls[0][0]
    expect(event.event_name).toBe('Engaged60s')
    expect(event.event_id).toMatch(/^eng\./)
    expect(event.custom_data).toEqual({ engaged_seconds: 60, page_count: 2 })
    expect(window.fbq).toHaveBeenCalledWith(
      'trackSingleCustom', expect.any(String),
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
    const downloads = queued().filter((args) => args[2] === 'DownloadClient')
    // Um `trackSingleCustom` por pixel do painel, todos com o mesmo eventID do servidor.
    expect(downloads.map((args) => [args[0], args[1]])).toEqual([
      ['trackSingleCustom', '111111111111111'],
      ['trackSingleCustom', '222222222222222'],
    ])
    expect(relay).toHaveBeenCalledTimes(1)
    const ids = downloads.map((args) => (args[4] as { eventID: string }).eventID)
    expect(new Set(ids)).toEqual(new Set([relay.mock.calls[0][0].event_id]))

    // Reconfigurar com um pixel a mais inicia só o novo.
    initTracking({ VITE_META_PIXEL_ID: '111111111111111,222222222222222,333333333333333' })
    expect(queued().filter((args) => args[0] === 'init').map((args) => args[1])).toEqual([
      '111111111111111',
      '222222222222222',
      '333333333333333',
    ])
  })
  it('never fires plain fbq track, so a pixel installed by an external GTM container gets none of our events', () => {
    // A agência inicia o pixel dela no mesmo fbq global da página.
    window.fbq?.('init', '999999999999999')
    ;(window.fbq as any).mockClear()

    trackPageView('/')
    trackRegistration('email')
    trackDownload('Client')
    trackEngagement('Engaged30s', { engaged_seconds: 30, page_count: 1 })

    const calls = (window.fbq as any).mock.calls as unknown[][]
    expect(calls.length).toBe(4)
    expect(calls.every((call) => ['trackSingle', 'trackSingleCustom'].includes(call[0] as string))).toBe(true)
    expect(calls.every((call) => call[1] === '123456789012345')).toBe(true)
  })

  it('publishes each Meta event to the dataLayer with its event_id when GTM is configured', () => {
    resetTrackingForTesting()
    initTracking({ VITE_META_PIXEL_ID: '123456789012345', VITE_GTM_ID: 'GTM-OURS1, GTM-AGENCY1' })
    window.fbq = vi.fn()
    setMetaServerRelay(relay)

    trackRegistration('email')

    const pushed = (window.dataLayer as Record<string, unknown>[]).filter(
      (item) => item.event === 'pdl_meta' && item.meta_event_name === 'CompleteRegistration',
    )
    expect(pushed).toEqual([
      {
        event: 'pdl_meta',
        meta_event_name: 'CompleteRegistration',
        meta_event_type: 'track',
        meta_event_id: relay.mock.calls[0][0].event_id,
        meta_params: { content_name: 'email' },
      },
    ])
  })

  it('does not publish Meta events to the dataLayer without GTM or without marketing consent', () => {
    trackDownload('Client')
    expect(((window as any).dataLayer ?? []).filter((item: any) => item.event === 'pdl_meta')).toEqual([])

    resetTrackingForTesting()
    initTracking({ VITE_META_PIXEL_ID: '123456789012345', VITE_GTM_ID: 'GTM-OURS1' })
    window.fbq = vi.fn()
    vi.spyOn(cookieConsent, 'hasMarketingConsent').mockReturnValue(false)
    ;(window as any).dataLayer = []
    trackDownload('Client')
    expect(((window as any).dataLayer ?? []).filter((item: any) => item.event === 'pdl_meta')).toEqual([])
  })

  it('loads every GTM container of the list and removes them all when the list changes', () => {
    resetTrackingForTesting()
    document.head.innerHTML = ''
    initTracking({ VITE_GTM_ID: 'GTM-OURS1,GTM-AGENCY1' })
    const sources = () => Array.from(document.querySelectorAll('script[id^="pdl-gtm-script"]')).map((node) => (node as HTMLScriptElement).src)
    expect(sources()).toEqual([
      'https://www.googletagmanager.com/gtm.js?id=GTM-OURS1',
      'https://www.googletagmanager.com/gtm.js?id=GTM-AGENCY1',
    ])

    initTracking({ VITE_GTM_ID: 'GTM-OURS1' })
    expect(sources()).toEqual(['https://www.googletagmanager.com/gtm.js?id=GTM-OURS1'])
  })

  it('sends the ad click as fbc on the registration when there is no _fbc cookie', () => {
    const at = new Date(Date.now() - 60_000)
    captureAttribution('https://pdl.example/?fbclid=IwAR_Real-1', 'https://l.facebook.com/', at)
    captureAttribution('https://pdl.example/register', 'https://l.facebook.com/')

    trackRegistration('email')

    expect(relay.mock.calls[0][0]).toMatchObject({ event_name: 'CompleteRegistration', fbc: `fb.1.${at.getTime()}.IwAR_Real-1` })
  })

  it('keeps the _fbc cookie of the same click and replaces it only by a newer click', () => {
    const at = Date.now() - 60_000
    document.cookie = `_fbc=fb.1.${at + 500}.IwAR_1; path=/`
    captureAttribution('https://pdl.example/?fbclid=IwAR_1', '', new Date(at))
    trackDownload('Client')
    expect(relay.mock.calls[0][0].fbc).toBe(`fb.1.${at + 500}.IwAR_1`)

    captureAttribution('https://pdl.example/?fbclid=IwAR_2', '', new Date(at + 30_000))
    trackDownload('Client')
    expect(relay.mock.calls[1][0].fbc).toBe(`fb.1.${at + 30_000}.IwAR_2`)
  })

  it('never makes up an fbc on a direct visit', () => {
    captureAttribution('https://pdl.example/register', '')
    trackRegistration('email')
    expect(relay.mock.calls[0][0]).toMatchObject({ fbc: '', fbclid: '' })
  })

  it('turns off the automatic PageView of the Pixel on route changes', () => {
    resetTrackingForTesting()
    delete (window as any).fbq
    initTracking({ VITE_META_PIXEL_ID: '123456789012345' })
    expect((window.fbq as any).disablePushState).toBe(true)
  })

  it('holds a registration made on the OAuth callback and sends it once on the next page', () => {
    resetTrackingForTesting()
    delete (window as any).fbq
    window.history.replaceState(null, '', '/auth/callback/google')
    initTracking({ VITE_META_PIXEL_ID: '123456789012345' })
    setMetaServerRelay(relay)
    trackRegistration('google')
    expect(relay).not.toHaveBeenCalled()

    window.history.replaceState(null, '', '/complete-account')
    trackPageView('/complete-account')
    trackPageView('/panel')

    const sent = relay.mock.calls.map(([event]) => event).filter((event) => event.event_name === 'CompleteRegistration')
    expect(sent).toHaveLength(1)
    expect(sent[0].custom_data).toEqual({ content_name: 'google' })
    const pixel = ((window.fbq as any).queue as unknown[][]).filter((args) => args[2] === 'CompleteRegistration')
    expect(pixel).toHaveLength(1)
    expect((pixel[0][4] as { eventID: string }).eventID).toBe(sent[0].event_id)
  })
})
