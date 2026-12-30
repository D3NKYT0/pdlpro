// @vitest-environment jsdom
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import {
  initTracking,
  isTrackingConfigured,
  parseTrackingConfig,
  reconfigureTrackingFromApi,
  resetTrackingForTesting,
  trackEvent,
  trackInitiateCheckout,
  trackLogin,
  trackPageView,
  trackPurchase,
  trackRegistration,
  updateTrackingConsent,
} from './tracking'
import * as cookieConsent from './cookieConsent'

describe('Paid Traffic & Analytics tracking', () => {
  beforeEach(() => {
    resetTrackingForTesting()
    document.head.innerHTML = ''
    delete (window as any).dataLayer
    delete (window as any).gtag
    delete (window as any).fbq
    delete (window as any)._fbq
    delete (window as any).ttq
    for (const key of Object.keys(window)) {
      if (key.startsWith('ga-disable-')) delete (window as unknown as Record<string, unknown>)[key]
    }

    vi.spyOn(cookieConsent, 'hasAnalyticsConsent').mockReturnValue(true)
    vi.spyOn(cookieConsent, 'hasMarketingConsent').mockReturnValue(true)
  })

  afterEach(() => {
    vi.restoreAllMocks()
    vi.unstubAllEnvs()
    resetTrackingForTesting()
    for (const key of Object.keys(window)) {
      if (key.startsWith('ga-disable-')) delete (window as unknown as Record<string, unknown>)[key]
    }
  })

  describe('parseTrackingConfig', () => {
    it('returns empty config when no variables are defined', () => {
      const config = parseTrackingConfig({})
      expect(config.gtagId).toBeUndefined()
      expect(config.googleAdsId).toBeUndefined()
      expect(config.gtmId).toBeUndefined()
      expect(config.metaPixelId).toBeUndefined()
      expect(config.tiktokPixelId).toBeUndefined()
      expect(isTrackingConfigured(config)).toBe(false)
    })

    it('sanitizes and trims env variable inputs', () => {
      const config = parseTrackingConfig({
        VITE_GTAG_ID: '  G-12345678  ',
        VITE_GOOGLE_ADS_ID: ' AW-99999 ',
        VITE_GOOGLE_ADS_CONVERSION_LABEL: ' label_xyz ',
        VITE_GTM_ID: ' GTM-ABCDEF ',
        VITE_META_PIXEL_ID: ' 1234567890 ',
        VITE_TIKTOK_PIXEL_ID: ' C1234567 ',
      })

      expect(config).toEqual({
        gtagId: 'G-12345678',
        googleAdsId: 'AW-99999',
        googleAdsConversionLabel: 'label_xyz',
        gtmId: 'GTM-ABCDEF',
        metaPixelId: '1234567890',
        tiktokPixelId: 'C1234567',
      })
      expect(isTrackingConfigured(config)).toBe(true)
    })
  })

  it('queues Google consent using the command format understood by GTM', () => {
    initTracking({ VITE_GTM_ID: 'GTM-TEST' })
    updateTrackingConsent({ analytics: true, marketing: false })
    const commands = (window.dataLayer || []).filter((entry: any) => entry[0] === 'consent')
    expect(commands.length).toBeGreaterThanOrEqual(2)
    for (const command of commands) {
      expect(Object.prototype.toString.call(command)).toBe('[object Arguments]')
    }
  })

  it('does not load direct marketing libraries before permission', () => {
    vi.mocked(cookieConsent.hasMarketingConsent).mockReturnValue(false)
    initTracking({ VITE_META_PIXEL_ID: 'META-TEST', VITE_TIKTOK_PIXEL_ID: 'TT-TEST' })
    expect(document.getElementById('pdl-meta-pixel-script')).toBeNull()
    expect(document.getElementById('pdl-tiktok-pixel-script')).toBeNull()
    updateTrackingConsent({ analytics: false, marketing: true })
    expect(document.getElementById('pdl-meta-pixel-script')).not.toBeNull()
    expect(document.getElementById('pdl-tiktok-pixel-script')).not.toBeNull()
  })

  it('delays Google loading and pageviews until permission is granted', () => {
    vi.mocked(cookieConsent.hasAnalyticsConsent).mockReturnValue(false)
    vi.mocked(cookieConsent.hasMarketingConsent).mockReturnValue(false)
    initTracking({ VITE_GTM_ID: 'GTM-DELAYED' })
    expect(document.getElementById('pdl-gtm-script')).toBeNull()
    vi.mocked(cookieConsent.hasAnalyticsConsent).mockReturnValue(true)
    updateTrackingConsent({ analytics: true, marketing: false })
    const loader = document.getElementById('pdl-gtm-script')
    expect(loader).not.toBeNull()
    expect(window.dataLayer?.filter((x: any) => x.event === 'page_view')).toHaveLength(1)
    updateTrackingConsent({ analytics: true, marketing: false })
    expect(document.getElementById('pdl-gtm-script')).toBe(loader)
    expect(window.dataLayer?.filter((x: any) => x.event === 'page_view')).toHaveLength(1)
    vi.mocked(cookieConsent.hasAnalyticsConsent).mockReturnValue(false)
    updateTrackingConsent({ analytics: false, marketing: false })
    trackEvent('discord_click')
    expect(window.dataLayer?.filter((x: any) => x.event === 'discord_click')).toHaveLength(0)
  })

  it('configures Ads after marketing is accepted later, keeping one loader', () => {
    vi.mocked(cookieConsent.hasMarketingConsent).mockReturnValue(false)
    initTracking({ VITE_GTAG_ID: 'G-TEST', VITE_GOOGLE_ADS_ID: 'AW-TEST' })
    const script = document.getElementById('pdl-gtag-script')
    expect(window.dataLayer?.filter((x: any) => x[0] === 'config' && x[1] === 'AW-TEST')).toHaveLength(0)
    vi.mocked(cookieConsent.hasMarketingConsent).mockReturnValue(true)
    updateTrackingConsent({ analytics: true, marketing: true })
    expect(document.getElementById('pdl-gtag-script')).toBe(script)
    expect(window.dataLayer?.filter((x: any) => x[0] === 'config' && x[1] === 'AW-TEST')).toHaveLength(1)
  })

  it('sends events to every GA4 property in the list, with one loader and per-ID opt-out', () => {
    initTracking({ VITE_GTAG_ID: 'G-FIRST111, G-SECOND22' })
    const scripts = document.querySelectorAll('script[src*="googletagmanager.com/gtag/js"]')
    expect(scripts).toHaveLength(1)
    expect((scripts[0] as HTMLScriptElement).src).toContain('id=G-FIRST111')
    for (const id of ['G-FIRST111', 'G-SECOND22']) {
      expect(window.dataLayer?.filter((x: any) => x[0] === 'config' && x[1] === id)).toHaveLength(1)
    }
    trackEvent('discord_click')
    expect(window.dataLayer?.filter((x: any) => x[0] === 'event' && x[1] === 'discord_click' && !x[2]?.send_to)).toHaveLength(1)
    updateTrackingConsent({ analytics: false, marketing: true })
    expect((window as unknown as Record<string, unknown>)['ga-disable-G-FIRST111']).toBe(true)
    expect((window as unknown as Record<string, unknown>)['ga-disable-G-SECOND22']).toBe(true)
    initTracking({ VITE_GTAG_ID: 'G-SECOND22' })
    expect((window as unknown as Record<string, unknown>)['ga-disable-G-FIRST111']).toBe(true)
  })

  it('loads every TikTok pixel in the list once, so each event reaches all of them', () => {
    initTracking({ VITE_TIKTOK_PIXEL_ID: 'CFIRST111, CSECOND22;CFIRST111' })
    const scripts = Array.from(document.querySelectorAll<HTMLScriptElement>('script[src*="analytics.tiktok.com"]'))
    expect(scripts.map(script => new URL(script.src).searchParams.get('sdkid'))).toEqual(['CFIRST111', 'CSECOND22'])
    expect(document.getElementById('pdl-tiktok-pixel-script')).toBe(scripts[0])
    expect(Object.keys((window.ttq as any)._i)).toEqual(['CFIRST111', 'CSECOND22'])
    initTracking({ VITE_TIKTOK_PIXEL_ID: 'CFIRST111,CSECOND22,CTHIRD333' })
    expect(document.querySelectorAll('script[src*="analytics.tiktok.com"]')).toHaveLength(3)
  })

  it('keeps Analytics disabled when only marketing is authorized', () => {
    vi.mocked(cookieConsent.hasAnalyticsConsent).mockReturnValue(false)
    initTracking({ VITE_GTAG_ID: 'G-PRIVATE', VITE_GOOGLE_ADS_ID: 'AW-MARKETING' })
    expect(window.dataLayer?.filter((x: any) => x[0] === 'config' && x[1] === 'G-PRIVATE')).toHaveLength(0)
    expect(window.dataLayer?.filter((x: any) => x[0] === 'config' && x[1] === 'AW-MARKETING')).toHaveLength(1)
    expect((window as unknown as Record<string, unknown>)['ga-disable-G-PRIVATE']).toBe(true)
  })

  describe('initTracking', () => {
    it('does not inject scripts when no IDs are configured', () => {
      initTracking({})
      expect(document.querySelectorAll('script')).toHaveLength(0)
      expect(window.gtag).toBeUndefined()
      expect(window.fbq).toBeUndefined()
    })

    it('initializes Google Tag (gtag.js) and Consent Mode v2', () => {
      initTracking({
        VITE_GTAG_ID: 'G-TEST1234',
        VITE_GOOGLE_ADS_ID: 'AW-55555',
      })

      const script = document.getElementById('pdl-gtag-script') as HTMLScriptElement
      expect(script).not.toBeNull()
      expect(script.src).toContain('googletagmanager.com/gtag/js?id=G-TEST1234')
      expect(typeof window.gtag).toBe('function')
      expect(Array.isArray(window.dataLayer)).toBe(true)

      // Verifica se o gtag foi chamado com consent e configs
      const calls = (window.dataLayer as any[])
      expect(calls.some(args => args[0] === 'consent' && args[1] === 'default')).toBe(true)
      expect(calls.some(args => args[0] === 'config' && args[1] === 'G-TEST1234')).toBe(true)
      expect(calls.some(args => args[0] === 'config' && args[1] === 'AW-55555')).toBe(true)
    })

    it('initializes Google Tag Manager (GTM)', () => {
      initTracking({
        VITE_GTM_ID: 'GTM-TEST999',
      })

      const script = document.getElementById('pdl-gtm-script') as HTMLScriptElement
      expect(script).not.toBeNull()
      expect(script.src).toContain('googletagmanager.com/gtm.js?id=GTM-TEST999')
      expect((window.dataLayer as any[])?.some(item => item.event === 'gtm.js')).toBe(true)
    })

    it('initializes Meta Pixel with fbevents loader', () => {
      initTracking({
        VITE_META_PIXEL_ID: '987654321',
      })

      const script = document.getElementById('pdl-meta-pixel-script') as HTMLScriptElement
      expect(script).not.toBeNull()
      expect(script.src).toContain('connect.facebook.net/en_US/fbevents.js')
      expect(typeof window.fbq).toBe('function')
    })

    it('is idempotent and avoids injecting duplicate scripts', () => {
      initTracking({ VITE_GTAG_ID: 'G-TEST1234' })
      initTracking({ VITE_GTAG_ID: 'G-TEST1234' })
      expect(document.querySelectorAll('#pdl-gtag-script')).toHaveLength(1)
    })
  })

  describe('updateTrackingConsent', () => {
    it('updates Google Consent Mode and Meta Pixel consent', () => {
      const gtagSpy = vi.fn()
      const fbqSpy = vi.fn()
      window.gtag = gtagSpy
      window.fbq = fbqSpy

      updateTrackingConsent({ analytics: true, marketing: false })

      expect(gtagSpy).toHaveBeenCalledWith('consent', 'update', {
        analytics_storage: 'granted',
        ad_storage: 'denied',
        ad_user_data: 'denied',
        ad_personalization: 'denied',
      })
      expect(fbqSpy).toHaveBeenCalledWith('consent', 'revoke')

      updateTrackingConsent({ analytics: true, marketing: true })
      expect(fbqSpy).toHaveBeenCalledWith('consent', 'grant')
    })

    it('retroactively dispatches PageView to Meta and TikTok when marketing consent is granted without duplicating', () => {
      vi.spyOn(cookieConsent, 'hasMarketingConsent').mockReturnValue(false)

      initTracking({
        VITE_META_PIXEL_ID: 'META-12345',
        VITE_TIKTOK_PIXEL_ID: 'TT-12345',
      })

      const fbqSpy = vi.fn()
      window.fbq = fbqSpy
      const ttqPageSpy = vi.fn()
      window.ttq = { page: ttqPageSpy, track: vi.fn(), grantConsent: vi.fn(), revokeConsent: vi.fn() }

      updateTrackingConsent({ analytics: true, marketing: true })

      expect(fbqSpy).toHaveBeenCalledWith('trackSingle', expect.any(String), 'PageView', {}, { eventID: expect.stringMatching(/^pv\./) })
      expect(ttqPageSpy).toHaveBeenCalled()

      // Segunda chamada com o mesmo consentimento não deve reenviar PageView duplicado
      fbqSpy.mockClear()
      ttqPageSpy.mockClear()
      updateTrackingConsent({ analytics: true, marketing: true })

      expect(fbqSpy).not.toHaveBeenCalledWith('trackSingle', expect.any(String), 'PageView', expect.anything(), expect.anything())
      expect(ttqPageSpy).not.toHaveBeenCalled()
    })
  })

  describe('reconfigureTrackingFromApi', () => {
    it('honors an explicit empty API field instead of resurrecting build-time IDs', () => {
      vi.stubEnv('VITE_GTAG_ID', 'G-BUILD')
      vi.stubEnv('VITE_GTM_ID', 'GTM-BUILD')
      const config = reconfigureTrackingFromApi({ gtag_id: '', gtm_id: '' })
      expect(config?.gtagId).toBeUndefined()
      expect(config?.gtmId).toBeUndefined()
      expect(document.querySelectorAll('script')).toHaveLength(0)
    })

    it('uses only GTM when the API overrides a direct build-time GA4 installation', () => {
      vi.stubEnv('VITE_GTAG_ID', 'G-BUILD')
      reconfigureTrackingFromApi({ gtag_id: '', gtm_id: 'GTM-PANEL' })
      expect(document.getElementById('pdl-gtag-script')).toBeNull()
      expect(document.getElementById('pdl-gtm-script')).not.toBeNull()
    })
    it('dynamically reconfigures tracking when IDs arrive via reconfigureTrackingFromApi', () => {
      initTracking({})
      expect(document.getElementById('pdl-gtag-script')).toBeNull()

      reconfigureTrackingFromApi({
        gtag_id: 'G-DYNAMIC999',
        meta_pixel_id: '9876543210',
      })

      const script = document.getElementById('pdl-gtag-script') as HTMLScriptElement
      expect(script).not.toBeNull()
      expect(script.src).toContain('googletagmanager.com/gtag/js?id=G-DYNAMIC999')
      expect(typeof window.fbq).toBe('function')
    })

    it('dispatches pageview for the active page when tracking is dynamically reconfigured', () => {
      initTracking({})
      const calls = (window.dataLayer as any[]) || []
      expect(calls.some((item) => item[0] === 'event' && item[1] === 'page_view')).toBe(false)

      reconfigureTrackingFromApi({
        gtag_id: 'G-DYNAMIC-PAGEVIEW',
      })

      const updatedCalls = (window.dataLayer as any[]) || []
      expect(
        updatedCalls.some(
          (item) => item[0] === 'event' && item[1] === 'page_view' && item[2]?.page_path === window.location.pathname,
        ),
      ).toBe(true)
    })
  })

  it('routes Google events once through GTM even when GA4 and Ads IDs are also present', () => {
    initTracking({ VITE_GTAG_ID: 'G-DIRECT', VITE_GTM_ID: 'GTM-PANEL', VITE_GOOGLE_ADS_ID: 'AW-DIRECT' })
    expect(document.getElementById('pdl-gtag-script')).toBeNull()
    window.gtag = vi.fn()
    window.dataLayer = []
    trackPageView('/unique')
    trackLogin('password')
    trackRegistration('email')
    trackInitiateCheckout(10)
    trackPurchase({ transactionId: 'unique', amount: 10 })
    trackEvent('custom')
    expect(window.gtag).not.toHaveBeenCalled()
    expect(window.dataLayer).toHaveLength(6)
    expect((window.dataLayer as any[]).map(item => item.event)).toEqual(['page_view', 'login', 'sign_up', 'begin_checkout', 'purchase', 'custom'])
  })

  it('does not restart GTM when an unrelated pixel setting changes', () => {
    initTracking({ VITE_GTM_ID: 'GTM-PANEL' })
    initTracking({ VITE_GTM_ID: 'GTM-PANEL', VITE_META_PIXEL_ID: 'NEW-PIXEL' })
    expect((window.dataLayer as any[]).filter(item => item.event === 'gtm.js')).toHaveLength(1)
    expect((window.dataLayer as any[]).filter(item => item.event === 'page_view')).toHaveLength(1)
  })

  it('does not reload the container when inactive direct Google IDs change', () => {
    initTracking({ VITE_GTM_ID: 'GTM-PANEL', VITE_GTAG_ID: 'G-OLD' })
    const loader = document.getElementById('pdl-gtm-script')
    initTracking({ VITE_GTM_ID: 'GTM-PANEL', VITE_GTAG_ID: 'G-NEW', VITE_GOOGLE_ADS_ID: 'AW-NEW' })
    expect(document.getElementById('pdl-gtm-script')).toBe(loader)
    expect((window.dataLayer as any[]).filter(item => item.event === 'gtm.js')).toHaveLength(1)
    expect(document.getElementById('pdl-gtag-script')).toBeNull()
  })

  it('replaces the direct loader and stops sending to an explicitly cleared destination', () => {
    initTracking({ VITE_GTAG_ID: 'G-OLD' })
    reconfigureTrackingFromApi({ gtag_id: '' })
    window.gtag = vi.fn()
    trackLogin()
    trackPageView('/disabled')
    expect(window.gtag).not.toHaveBeenCalled()
    expect(document.getElementById('pdl-gtag-script')).toBeNull()
    expect((window as unknown as Record<string, unknown>)['ga-disable-G-OLD']).toBe(true)
    reconfigureTrackingFromApi({ gtag_id: 'G-NEW' })
    expect((document.getElementById('pdl-gtag-script') as HTMLScriptElement).src).toContain('G-NEW')
    expect((window as unknown as Record<string, unknown>)['ga-disable-G-NEW']).toBe(false)
  })

  describe('event dispatchers', () => {
    beforeEach(() => {
      initTracking({
        VITE_GTAG_ID: 'G-TEST',
        VITE_GOOGLE_ADS_ID: 'AW-ADS',
        VITE_GOOGLE_ADS_CONVERSION_LABEL: 'conv_label_123',
        VITE_META_PIXEL_ID: 'META-123',
        VITE_TIKTOK_PIXEL_ID: 'TT-123',
      })

      window.gtag = vi.fn()
      window.fbq = vi.fn()
      window.ttq = {
        page: vi.fn(),
        track: vi.fn(),
      }
    })

    it('dispatches pageview to all active providers when consented', () => {
      trackPageView('/panel/wallet', 'Minha Carteira')

      expect(window.gtag).toHaveBeenCalledWith('event', 'page_view', {
        page_path: '/panel/wallet',
        page_location: `${window.location.origin}/panel/wallet`,
        page_title: 'Minha Carteira',
      })
      expect(
        (window.dataLayer as any[])?.some(
          (item) => item.event === 'page_view' && item.page_path === '/panel/wallet',
        ),
      ).toBe(false)
      expect(window.fbq).toHaveBeenCalledWith('trackSingle', expect.any(String), 'PageView', {}, { eventID: expect.stringMatching(/^pv\./) })
      expect(window.ttq?.page).toHaveBeenCalled()
    })

    it('dispatches registration conversion event', () => {
      trackRegistration('email')

      expect(window.gtag).toHaveBeenCalledWith('event', 'sign_up', { method: 'email' })
      expect(window.fbq).toHaveBeenCalledWith('trackSingle', expect.any(String), 'CompleteRegistration', { content_name: 'email' }, { eventID: expect.stringMatching(/^reg\./) })
      expect(window.ttq?.track).toHaveBeenCalledWith('CompleteRegistration', { content_name: 'email' })
    })

    it('dispatches login event to analytics', () => {
      trackLogin('password')
      expect(window.gtag).toHaveBeenCalledWith('event', 'login', { method: 'password' })
    })

    it('dispatches checkout initiation event', () => {
      trackInitiateCheckout(50, 'BRL')

      expect(window.gtag).toHaveBeenCalledWith('event', 'begin_checkout', { value: 50, currency: 'BRL' })
      expect(window.fbq).toHaveBeenCalledWith('trackSingle', expect.any(String), 'InitiateCheckout', { value: 50, currency: 'BRL' }, { eventID: expect.stringMatching(/^checkout\./) })
      expect(window.ttq?.track).toHaveBeenCalledWith('InitiateCheckout', { value: 50, currency: 'BRL' })
    })

    it('dispatches purchase conversion event including Google Ads label', () => {
      trackPurchase({
        transactionId: 'tx-123',
        amount: 100,
        currency: 'BRL',
        items: [{ id: 'pkg-1', name: 'Pacote 1000 Coins', price: 100, quantity: 1 }],
      })

      // GA4 Purchase
      expect(window.gtag).toHaveBeenCalledWith('event', 'purchase', expect.objectContaining({
        transaction_id: 'tx-123',
        value: 100,
        currency: 'BRL',
      }))

      // Google Ads Conversion
      expect(window.gtag).toHaveBeenCalledWith('event', 'conversion', {
        send_to: 'AW-ADS/conv_label_123',
        value: 100,
        currency: 'BRL',
        transaction_id: 'tx-123',
      })

      // Meta Purchase
      expect(window.fbq).toHaveBeenCalledWith('trackSingle', expect.any(String), 'Purchase', expect.objectContaining({
        value: 100,
        currency: 'BRL',
      }), { eventID: 'purchase.tx-123' })

      // TikTok Payment
      expect(window.ttq?.track).toHaveBeenCalledWith('CompletePayment', {
        value: 100,
        currency: 'BRL',
      })
    })

    it('dispatches custom event via trackEvent', () => {
      trackEvent('custom_quest_claim', { quest_id: 'q10' })

      expect(window.gtag).toHaveBeenCalledWith('event', 'custom_quest_claim', { quest_id: 'q10' })
      expect(window.fbq).toHaveBeenCalledWith('trackSingleCustom', expect.any(String), 'custom_quest_claim', { quest_id: 'q10' }, { eventID: expect.stringMatching(/^ev\./) })
      expect(window.ttq?.track).toHaveBeenCalledWith('custom_quest_claim', { quest_id: 'q10' })
    })

    it('respects revoked consent and blocks marketing pixels', () => {
      vi.spyOn(cookieConsent, 'hasMarketingConsent').mockReturnValue(false)
      vi.spyOn(cookieConsent, 'hasAnalyticsConsent').mockReturnValue(true)

      trackPageView('/home')

      expect(window.gtag).toHaveBeenCalled()
      expect(window.fbq).not.toHaveBeenCalled()
      expect(window.ttq?.page).not.toHaveBeenCalled()
    })

    it.each([
      '/reset-password?token=SIMULADO',
      '/verify-email?token=SIMULADO',
      '/auth/callback/google?code=SIMULADO&state=FICTICIO',
    ])('does not dispatch any provider event for the sensitive route %s', (path) => {
      trackPageView(path, 'Sensível')

      expect(window.gtag).not.toHaveBeenCalled()
      expect(window.fbq).not.toHaveBeenCalled()
      expect(window.ttq?.page).not.toHaveBeenCalled()
      expect(JSON.stringify(window.dataLayer ?? [])).not.toContain('SIMULADO')
    })

    it('strips query strings and character identifiers before dispatching', () => {
      trackPageView('/panel/accounts?link_token=SIMULADO', 'Contas')
      trackPageView('/panel/accounts/CONTA_TESTE/123', 'Personagem')

      const calls = vi.mocked(window.gtag!).mock.calls
      expect(JSON.stringify(calls)).not.toContain('SIMULADO')
      expect(JSON.stringify(calls)).not.toContain('CONTA_TESTE')
      expect(window.gtag).toHaveBeenCalledWith('event', 'page_view', expect.objectContaining({ page_path: '/panel/accounts' }))
      expect(window.gtag).toHaveBeenCalledWith(
        'event',
        'page_view',
        expect.objectContaining({ page_path: '/panel/accounts/:login/:charId' }),
      )
      expect(window.gtag).toHaveBeenCalledWith('set', expect.objectContaining({ page_path: '/panel/accounts/:login/:charId' }))
    })

    it('does not dispatch pageview before analytics consent is granted', () => {
      vi.spyOn(cookieConsent, 'hasAnalyticsConsent').mockReturnValue(false)

      trackPageView('/home')

      expect(window.gtag).not.toHaveBeenCalled()
    })
  })

  it('defers tag loading while the first page is a sensitive route', () => {
    window.history.replaceState(null, '', '/reset-password')
    try {
      initTracking({ VITE_GTAG_ID: 'G-DEFER', VITE_META_PIXEL_ID: 'META-DEFER' })
      expect(document.getElementById('pdl-gtag-script')).toBeNull()
      expect(document.getElementById('pdl-meta-pixel-script')).toBeNull()

      updateTrackingConsent({ analytics: true, marketing: true })
      expect(document.getElementById('pdl-gtag-script')).toBeNull()
      expect(document.getElementById('pdl-meta-pixel-script')).toBeNull()

      window.history.replaceState(null, '', '/login')
      trackPageView('/login', 'Entrar')
      expect(document.getElementById('pdl-gtag-script')).not.toBeNull()
      expect(document.getElementById('pdl-meta-pixel-script')).not.toBeNull()
    } finally {
      window.history.replaceState(null, '', '/')
    }
  })
})
