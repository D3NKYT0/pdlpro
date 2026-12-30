import { hasAnalyticsConsent, hasMarketingConsent } from './cookieConsent'
import { isTrackingBlockedPath, sanitizedPageLocation, sanitizeTrackedPath } from './trackingPrivacy'
import { readMetaClick } from './attribution'

export interface TrackingEnv {
  VITE_GTAG_ID?: string
  VITE_GOOGLE_ADS_ID?: string
  VITE_GOOGLE_ADS_CONVERSION_LABEL?: string
  VITE_GTM_ID?: string
  VITE_META_PIXEL_ID?: string
  VITE_TIKTOK_PIXEL_ID?: string
}

export interface TrackingConfig {
  gtagId?: string
  googleAdsId?: string
  googleAdsConversionLabel?: string
  gtmId?: string
  metaPixelId?: string
  tiktokPixelId?: string
}

export interface PurchaseItem {
  id: string
  name: string
  price: number
  quantity: number
}

export interface PurchaseTrackingPayload {
  transactionId: string
  amount: number
  currency?: string
  items?: PurchaseItem[]
}

/**
 * Cópia de um evento do Pixel enviada ao backend, que a repete pela Conversions API.
 * O `event_id` é o mesmo usado no `fbq(..., { eventID })`, para a Meta deduplicar.
 */
export interface MetaServerEvent {
  event_name: string
  event_id: string
  marketing_consent: true
  event_source_url: string
  custom_data?: Record<string, unknown>
  fbp?: string
  fbc?: string
  fbclid?: string
}

export type MetaServerRelay = (event: MetaServerEvent) => void

declare global {
  interface Window {
    dataLayer?: unknown[]
    gtag?: (...args: unknown[]) => void
    fbq?: (...args: unknown[]) => void
    _fbq?: unknown
    ttq?: {
      page: () => void
      track: (event: string, params?: Record<string, unknown>) => void
      grantConsent?: () => void
      revokeConsent?: () => void
      [key: string]: unknown
    }
  }
}

let loadedGoogleKey: string | null = null
let lastGoogleDispatchedPath: string | null = null
let consentInitialized = false
const initializedMetaIds = new Set<string>()
const initializedTikTokIds = new Set<string>()
const TIKTOK_SDK = 'https://analytics.tiktok.com/i18n/pixel/events.js'
let initialized = false
let activeConfig: TrackingConfig | null = null
let lastDispatchedPath: string | null = null
let lastMetaDispatchedPath: string | null = null
let lastTiktokDispatchedPath: string | null = null
/** Tags adiadas porque a página inicial era uma rota sensível (token na URL). */
let deferredLoad = false
// Cadastro concluído numa rota sem tags (retorno do OAuth): sai na próxima página medida.
let pendingRegistration: string | null = null
/** Envio ao backend (Conversions API). Injetado no bootstrap: `lib/` não faz HTTP. */
let serverRelay: MetaServerRelay | null = null

/** Define (ou remove) o envio dos eventos Meta ao servidor. */
export function setMetaServerRelay(relay: MetaServerRelay | null) {
  serverRelay = relay
}

/** ID único do evento, compartilhado entre Pixel, Conversions API e dataLayer. */
export function newEventId(prefix: string): string {
  const random =
    typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function'
      ? crypto.randomUUID()
      : `${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 12)}`
  return `${prefix}.${random}`
}

/** Lê um cookie first-party (ex.: `_fbp`, `_fbc` criados pelo Pixel). */
export function readCookie(name: string): string {
  if (typeof document === 'undefined') return ''
  const prefix = `${name}=`
  for (const part of document.cookie ? document.cookie.split(';') : []) {
    const item = part.trim()
    if (item.startsWith(prefix)) {
      try {
        return decodeURIComponent(item.slice(prefix.length))
      } catch {
        return item.slice(prefix.length)
      }
    }
  }
  return ''
}

/**
 * `fbc` do clique mais recente. Vale o cookie `_fbc` do Pixel; sem ele (consentimento dado
 * depois de trocar de página, Pixel bloqueado) ou com um clique mais novo que o cookie, monta
 * `fb.1.<ms>.<fbclid>` com a hora em que o clique chegou, sem alterar o `fbclid`.
 */
function currentFbc(click: ReturnType<typeof readMetaClick>): string {
  const cookie = readCookie('_fbc')
  if (!click) return cookie
  const seenAt = Date.parse(click.captured_at)
  const [, , cookieAt, ...cookieId] = cookie.split('.')
  if (cookie && (cookieId.join('.') === click.fbclid || Number(cookieAt) >= seenAt)) return cookie
  return `fb.1.${seenAt}.${click.fbclid}`
}

/** Sinais do Pixel e página atual (sem query string) para casar o evento no servidor. */
export function metaBrowserSignals(path?: string): Pick<MetaServerEvent, 'event_source_url' | 'fbp' | 'fbc' | 'fbclid'> {
  const current = path ?? (typeof window === 'undefined' ? '/' : currentPathname())
  const click = readMetaClick()
  return {
    event_source_url: sanitizedPageLocation(current) ?? '',
    fbp: readCookie('_fbp'),
    fbc: currentFbc(click),
    fbclid: click?.fbclid ?? '',
  }
}

/** IDs de pixel da Meta: aceita vários separados por vírgula, ponto e vírgula ou espaço. */
export function parseMetaPixelIds(value?: string): string[] {
  const ids: string[] = []
  for (const item of String(value || '').split(/[\s,;]+/)) {
    if (/^[A-Za-z0-9_-]{1,40}$/.test(item) && !ids.includes(item)) ids.push(item)
  }
  return ids
}

/** IDs do GA4 (`G-…`): aceita vários separados por vírgula; cada evento vai para todos. */
export function parseGtagIds(value?: string): string[] {
  return parseMetaPixelIds(value)
}

function setGoogleAnalyticsDisabled(value: string | undefined, disabled: boolean) {
  for (const id of parseGtagIds(value)) {
    (window as unknown as Record<string, unknown>)[`ga-disable-${id}`] = disabled
  }
}

/** IDs de contêiner do GTM (`GTM-…`): vários separados por vírgula; todos carregam na página. */
export function parseGtmIds(value?: string): string[] {
  return parseMetaPixelIds(value)
}

/** IDs de pixel do TikTok: aceita vários separados por vírgula, ponto e vírgula ou espaço. */
export function parseTikTokPixelIds(value?: string): string[] {
  return parseMetaPixelIds(value)
}

/**
 * Carrega mais um pixel do TikTok na mesma página, como o `ttq.load` do snippet oficial:
 * registra a instância e injeta o `events.js` com o `sdkid`. Cada `ttq.track`/`ttq.page`
 * sem instância vai para todos os pixels carregados, para um pixel novo treinar com o volume
 * de um já aquecido.
 */
function loadTikTokPixel(ttq: any, pixelId: string) {
  ttq._i = ttq._i || {}
  ttq._i[pixelId] = []
  ttq._i[pixelId]._u = TIKTOK_SDK
  ttq._t = ttq._t || {}
  ttq._t[pixelId] = Date.now()
  ttq._o = ttq._o || {}
  ttq._o[pixelId] = {}
  const scriptId = initializedTikTokIds.size === 0 ? 'pdl-tiktok-pixel-script' : `pdl-tiktok-pixel-script-${pixelId}`
  injectScript(scriptId, `${TIKTOK_SDK}?sdkid=${encodeURIComponent(pixelId)}&lib=ttq`)
}

function metaReady(consented?: boolean): boolean {
  return Boolean((consented ?? hasMarketingConsent()) && activeConfig?.metaPixelId && typeof window !== 'undefined' && typeof window.fbq === 'function')
}

/** Pixels da Meta cadastrados no painel que já foram iniciados nesta página. */
function panelMetaPixelIds(): string[] {
  return parseMetaPixelIds(activeConfig?.metaPixelId).filter((id) => initializedMetaIds.has(id))
}

/**
 * Envia um evento ao Pixel com `eventID` e pede ao servidor para repeti-lo pela Conversions API.
 * Sem consentimento de marketing ou sem Pixel configurado, nada é enviado.
 *
 * Usa `trackSingle`/`trackSingleCustom` em cada pixel do painel: um pixel instalado por fora
 * (por exemplo pelo contêiner do GTM de uma agência) não recebe os eventos do site. O mesmo
 * evento vai ao `dataLayer` como `pdl_meta`, com o `event_id`, para tags externas reaproveitarem.
 */
function sendMetaEvent(
  kind: 'track' | 'trackCustom',
  name: string,
  eventId: string,
  params?: Record<string, unknown>,
  options: { relay?: boolean; path?: string; consented?: boolean } = {},
) {
  if (!metaReady(options.consented)) return
  const single = kind === 'track' ? 'trackSingle' : 'trackSingleCustom'
  for (const pixelId of panelMetaPixelIds()) {
    window.fbq?.(single, pixelId, name, params ?? {}, { eventID: eventId })
  }
  pushMetaDataLayer(kind, name, eventId, params)
  if (options.relay === false || !serverRelay) return
  try {
    serverRelay({
      event_name: name,
      event_id: eventId,
      marketing_consent: true,
      custom_data: params ?? {},
      ...metaBrowserSignals(options.path),
    })
  } catch {
    /* o rastreamento nunca interrompe a navegação */
  }
}

/**
 * Publica o evento Meta no `dataLayer` (só com GTM configurado e consentimento de marketing,
 * já checado por quem chama). Uma tag do GTM pode disparar o próprio pixel com o mesmo
 * `eventID`, para deduplicar com uma Conversions API própria.
 */
function pushMetaDataLayer(kind: 'track' | 'trackCustom', name: string, eventId: string, params?: Record<string, unknown>) {
  if (!activeConfig?.gtmId || typeof window === 'undefined') return
  window.dataLayer = window.dataLayer || []
  window.dataLayer.push({
    event: 'pdl_meta',
    meta_event_name: name,
    meta_event_type: kind,
    meta_event_id: eventId,
    meta_params: { ...(params ?? {}) },
  })
}

function currentPathname(): string {
  return typeof window === 'undefined' ? '/' : window.location.pathname || '/'
}

/** Carrega as bibliotecas permitidas pelo consentimento atual. */
function loadConsentedLibraries(config: TrackingConfig) {
  const allowAnalytics = hasAnalyticsConsent()
  const allowMarketing = hasMarketingConsent()
  if (allowAnalytics || allowMarketing) loadGoogleLibraries(config)
  if (allowMarketing) loadMarketingPixels(config)
}

/** Define o consentimento antes da API e usa o protocolo oficial de comandos Google. */
export function initializeTrackingConsent() {
  if (typeof window === 'undefined') return
  window.dataLayer = window.dataLayer || []
  if (typeof window.gtag !== 'function') {
    window.gtag = function gtag() {
      // GTM diferencia comandos (Arguments) de arrays comuns no dataLayer.
      window.dataLayer?.push(arguments)
    }
  }
  if (consentInitialized) return
  consentInitialized = true
  const analytics = hasAnalyticsConsent()
  const marketing = hasMarketingConsent()
  window.gtag?.('consent', 'default', {
    analytics_storage: analytics ? 'granted' : 'denied',
    ad_storage: marketing ? 'granted' : 'denied',
    ad_user_data: marketing ? 'granted' : 'denied',
    ad_personalization: marketing ? 'granted' : 'denied',
  })
  window.dataLayer.push({ pdl_consent: { analytics, marketing } })
}

/**
 * Normaliza e higieniza variáveis de ambiente de tráfego pago e métricas.
 */
export function parseTrackingConfig(env: TrackingEnv = import.meta.env): TrackingConfig {
  const sanitize = (val?: string) => {
    if (!val) return undefined
    const trimmed = String(val).trim()
    return trimmed.length > 0 ? trimmed : undefined
  }

  return {
    gtagId: sanitize(env.VITE_GTAG_ID),
    googleAdsId: sanitize(env.VITE_GOOGLE_ADS_ID),
    googleAdsConversionLabel: sanitize(env.VITE_GOOGLE_ADS_CONVERSION_LABEL),
    gtmId: sanitize(env.VITE_GTM_ID),
    metaPixelId: sanitize(env.VITE_META_PIXEL_ID),
    tiktokPixelId: sanitize(env.VITE_TIKTOK_PIXEL_ID),
  }
}

export function isTrackingConfigured(config: TrackingConfig): boolean {
  return Boolean(
    config.gtagId ||
    config.googleAdsId ||
    config.gtmId ||
    config.metaPixelId ||
    config.tiktokPixelId,
  )
}

function injectScript(id: string, src: string): HTMLScriptElement | null {
  if (typeof document === 'undefined') return null
  if (document.getElementById(id)) return null

  const script = document.createElement('script')
  script.id = id
  script.src = src
  script.async = true
  document.head.appendChild(script)
  return script
}

/**
 * Permite reconfigurar o tracking dinamicamente com dados da API pública (ex: /public/server/info/).
 */
export function reconfigureTrackingFromApi(info?: {
  gtag_id?: string
  google_ads_id?: string
  google_ads_conversion_label?: string
  gtm_id?: string
  meta_pixel_id?: string
  tiktok_pixel_id?: string
}): TrackingConfig | null {
  if (!info) return activeConfig
  const env: TrackingEnv = {
    VITE_GTAG_ID: info.gtag_id ?? import.meta.env.VITE_GTAG_ID,
    VITE_GOOGLE_ADS_ID: info.google_ads_id ?? import.meta.env.VITE_GOOGLE_ADS_ID,
    VITE_GOOGLE_ADS_CONVERSION_LABEL:
      info.google_ads_conversion_label ??
      import.meta.env.VITE_GOOGLE_ADS_CONVERSION_LABEL,
    VITE_GTM_ID: info.gtm_id ?? import.meta.env.VITE_GTM_ID,
    VITE_META_PIXEL_ID: info.meta_pixel_id ?? import.meta.env.VITE_META_PIXEL_ID,
    VITE_TIKTOK_PIXEL_ID: info.tiktok_pixel_id ?? import.meta.env.VITE_TIKTOK_PIXEL_ID,
  }
  return initTracking(env)
}

/**
 * Inicializa os provedores de tráfego pago configurados no .env ou via API respeitando o LGPD/Consent.
 */
export function initTracking(env: TrackingEnv = import.meta.env): TrackingConfig {
  const config = parseTrackingConfig(env)
  if (initialized && activeConfig) {
    const isSame =
      activeConfig.gtagId === config.gtagId &&
      activeConfig.googleAdsId === config.googleAdsId &&
      activeConfig.googleAdsConversionLabel === config.googleAdsConversionLabel &&
      activeConfig.gtmId === config.gtmId &&
      activeConfig.metaPixelId === config.metaPixelId &&
      activeConfig.tiktokPixelId === config.tiktokPixelId
    if (isSame) return activeConfig
  }

  const googleChanged = !initialized || activeConfig?.gtmId !== config.gtmId ||
    (!config.gtmId && (activeConfig?.gtagId !== config.gtagId || activeConfig?.googleAdsId !== config.googleAdsId))
  if (googleChanged) {
    lastDispatchedPath = null
    lastGoogleDispatchedPath = null
    loadedGoogleKey = null
  }
  if (typeof window !== 'undefined' && activeConfig?.gtagId && !config.gtmId &&
      activeConfig.gtagId !== config.gtagId) {
    const kept = parseGtagIds(config.gtagId)
    for (const id of parseGtagIds(activeConfig.gtagId)) {
      if (!kept.includes(id)) (window as unknown as Record<string, unknown>)[`ga-disable-${id}`] = true
    }
  }
  if (typeof document !== 'undefined' && activeConfig && googleChanged) {
    document.getElementById('pdl-gtag-script')?.remove()
    document.querySelectorAll('[id^="pdl-gtm-script"]').forEach((node) => node.remove())
  }
  if (typeof window !== 'undefined' && config.gtagId && !config.gtmId) {
    setGoogleAnalyticsDisabled(config.gtagId, !hasAnalyticsConsent())
  }
  activeConfig = config

  if (typeof window === 'undefined') return config
  if (!isTrackingConfigured(config)) {
    initialized = true
    return config
  }

  // Rotas com token na URL não carregam tags: o carregamento espera a próxima página permitida.
  if (isTrackingBlockedPath(currentPathname())) {
    deferredLoad = true
  } else {
    deferredLoad = false
    loadConsentedLibraries(config)
  }

  initialized = true

  // Se o tracking foi configurado e a rota inicial ainda não teve page_view disparado, dispara agora
  if (typeof window !== 'undefined' && isTrackingConfigured(config)) {
    const currentPath = (window.location.pathname || '/') + (window.location.search || '')
    if (lastDispatchedPath !== currentPath) {
      trackPageView(currentPath, typeof document !== 'undefined' ? document.title : undefined)
    }
  }

  return config
}

/** Carrega Google somente após uma autorização opcional, sem duplicar o contêiner. */
function loadGoogleLibraries(config: TrackingConfig) {
  const analyticsId = hasAnalyticsConsent() ? config.gtagId : undefined
  const adsId = hasMarketingConsent() ? config.googleAdsId : undefined
  const key = config.gtmId || `${analyticsId || ''}|${adsId || ''}`
  if (key === '|' || loadedGoogleKey === key) return
  loadedGoogleKey = key
  // 1. Google Tag (gtag.js) / Google Ads
  const analyticsIds = parseGtagIds(analyticsId)
  const googlePrimaryId = config.gtmId ? undefined : analyticsIds[0] || adsId
  if (googlePrimaryId || config.gtmId) {
    initializeTrackingConsent()

    if (googlePrimaryId) {
      injectScript('pdl-gtag-script', `https://www.googletagmanager.com/gtag/js?id=${encodeURIComponent(googlePrimaryId)}`)

      window.gtag?.('js', new Date())
      // Vários GA4: cada `gtag('event', …)` sem `send_to` vai para todas as propriedades.
      for (const id of analyticsIds) {
        window.gtag?.('config', id, { send_page_view: false })
      }
      if (hasMarketingConsent() && config.googleAdsId && !parseGtagIds(config.gtagId).includes(config.googleAdsId)) {
        window.gtag?.('config', config.googleAdsId)
      }
    }
  }

  // 2. Google Tag Manager (GTM): vários contêineres dividem o mesmo dataLayer, como no snippet oficial.
  const gtmIds = parseGtmIds(config.gtmId)
  if (gtmIds.length) {
    window.dataLayer = window.dataLayer || []
    window.dataLayer.push({ 'gtm.start': new Date().getTime(), event: 'gtm.js' })
    gtmIds.forEach((id, index) => {
      const scriptId = index === 0 ? 'pdl-gtm-script' : `pdl-gtm-script-${id}`
      injectScript(scriptId, `https://www.googletagmanager.com/gtm.js?id=${encodeURIComponent(id)}`)
    })
  }

}

/** Carrega pixels diretos somente após autorização de marketing. */
function loadMarketingPixels(config: TrackingConfig) {
  const allowMarketing = true
  // 3. Meta Pixel (Facebook Pixel)
  if (config.metaPixelId) {
    if (!window.fbq) {
      const fbq: any = function (...args: unknown[]) {
        if (fbq.callMethod) {
          fbq.callMethod(...args)
        } else {
          fbq.queue.push(args)
        }
      }
      fbq.push = fbq
      fbq.loaded = true
      fbq.version = '2.0'
      fbq.queue = []
      window.fbq = fbq
      window._fbq = fbq
      injectScript('pdl-meta-pixel-script', 'https://connect.facebook.net/en_US/fbevents.js')
    }

    if (typeof window.fbq === 'function') {
      // O site já envia um PageView por página, com `eventID` e cópia na Conversions API. Sem
      // isto, o Pixel dispara outro, sem ID, a cada troca de rota (history.pushState).
      ;(window.fbq as { disablePushState?: boolean }).disablePushState = true
      if (allowMarketing) {
        window.fbq('consent', 'grant')
      } else {
        window.fbq('consent', 'revoke')
      }
      // Vários pixels: cada `fbq('track', …)` sem ID vai para todos os pixels iniciados,
      // com o mesmo eventID. Assim um pixel novo recebe o volume de um pixel já treinado.
      for (const pixelId of parseMetaPixelIds(config.metaPixelId)) {
        if (initializedMetaIds.has(pixelId)) continue
        window.fbq('init', pixelId)
        initializedMetaIds.add(pixelId)
      }
    }
  }

  // 4. TikTok Pixel
  if (config.tiktokPixelId) {
    if (!window.ttq) {
      const ttq: any = []
      window.ttq = ttq
      ttq.methods = [
        'page',
        'track',
        'identify',
        'instances',
        'debug',
        'on',
        'off',
        'once',
        'ready',
        'alias',
        'group',
        'enableCookie',
        'disableCookie',
        'holdConsent',
        'revokeConsent',
        'grantConsent',
      ]
      ttq.setAndDefer = function (t: any, e: string) {
        t[e] = function (...args: unknown[]) {
          t.push([e, ...args])
        }
      }
      for (let i = 0; i < ttq.methods.length; i++) {
        ttq.setAndDefer(ttq, ttq.methods[i])
      }
    }

    if (typeof window.ttq?.grantConsent === 'function' && typeof window.ttq?.revokeConsent === 'function') {
      if (allowMarketing) {
        window.ttq.grantConsent()
      } else {
        window.ttq.revokeConsent()
      }
    }
    // Vários pixels: todos carregados na mesma página recebem cada evento.
    for (const pixelId of parseTikTokPixelIds(config.tiktokPixelId)) {
      if (initializedTikTokIds.has(pixelId)) continue
      if (typeof (window.ttq as any)?.load === 'function') {
        ;(window.ttq as any).load(pixelId)
      } else {
        loadTikTokPixel(window.ttq, pixelId)
      }
      initializedTikTokIds.add(pixelId)
    }
  }

}

/**
 * Atualiza o estado de consentimento dos pixels dinamicamente ao aceitar o cookie banner.
 */
export function updateTrackingConsent(consent: { analytics: boolean; marketing: boolean }) {
  if (typeof window === 'undefined') return
  initializeTrackingConsent()
  if (activeConfig?.gtagId) {
    setGoogleAnalyticsDisabled(activeConfig.gtagId, !consent.analytics)
  }
  const blockedRoute = isTrackingBlockedPath(currentPathname())
  if (blockedRoute && activeConfig && (consent.analytics || consent.marketing)) deferredLoad = true
  if (consent.marketing && activeConfig && !blockedRoute) loadMarketingPixels(activeConfig)

  const currentPath =
    lastDispatchedPath || (typeof window !== 'undefined' ? (window.location.pathname || '/') + (window.location.search || '') : null)

  // Google Consent Mode v2
  if (typeof window.gtag === 'function') {
    window.gtag?.('consent', 'update', {
      analytics_storage: consent.analytics ? 'granted' : 'denied',
      ad_storage: consent.marketing ? 'granted' : 'denied',
      ad_user_data: consent.marketing ? 'granted' : 'denied',
      ad_personalization: consent.marketing ? 'granted' : 'denied',
    })
  }

  if (activeConfig && (consent.analytics || consent.marketing) && !blockedRoute) {
    loadGoogleLibraries(activeConfig)
  }
  if (!blockedRoute && consent.analytics && activeConfig && currentPath && lastGoogleDispatchedPath !== currentPath) {
    trackPageView(currentPath)
  }

  // Contrato para tags externas do GTM: estado sempre booleano e atualização explícita.
  window.dataLayer?.push({ event: 'pdl_consent_update', pdl_consent: { ...consent } })

  // Meta Pixel
  if (typeof window.fbq === 'function') {
    window.fbq('consent', consent.marketing ? 'grant' : 'revoke')
    if (
      !blockedRoute &&
      consent.marketing &&
      activeConfig?.metaPixelId &&
      currentPath &&
      lastMetaDispatchedPath !== currentPath
    ) {
      sendMetaEvent('track', 'PageView', newEventId('pv'), undefined, { path: currentPath, consented: consent.marketing })
      lastMetaDispatchedPath = currentPath
      lastDispatchedPath = currentPath
    }
  }

  // TikTok Pixel
  if (typeof window.ttq === 'object' && window.ttq) {
    if (consent.marketing && typeof window.ttq.grantConsent === 'function') {
      window.ttq.grantConsent()
      if (
        !blockedRoute &&
        typeof window.ttq.page === 'function' &&
        activeConfig?.tiktokPixelId &&
        currentPath &&
        lastTiktokDispatchedPath !== currentPath
      ) {
        window.ttq.page()
        lastTiktokDispatchedPath = currentPath
        lastDispatchedPath = currentPath
      }
    } else if (!consent.marketing && typeof window.ttq.revokeConsent === 'function') {
      window.ttq.revokeConsent()
    }
  }
}

/** Envia cada evento por um único transporte Google; GTM tem precedência. */
function dispatchGoogleEvent(name: string, params?: Record<string, unknown>) {
  if (!hasAnalyticsConsent()) return
  if (activeConfig?.gtmId) {
    window.dataLayer?.push({ event: name, ...params })
  } else if ((activeConfig?.gtagId || activeConfig?.googleAdsId) && typeof window.gtag === 'function') {
    window.gtag?.('event', name, params)
  }
}

/**
 * Dispara visualização de página na SPA em todos os provedores habilitados e consentidos.
 */
export function trackPageView(path: string, title?: string) {
  if (typeof window === 'undefined') return
  if (!activeConfig || !isTrackingConfigured(activeConfig)) return

  // Rotas sensíveis não geram evento; as demais seguem sem query e sem identificadores.
  const safePath = sanitizeTrackedPath(path)
  if (safePath === null) return
  if (deferredLoad) {
    deferredLoad = false
    loadConsentedLibraries(activeConfig)
  }

  lastDispatchedPath = path
  const allowMarketing = hasMarketingConsent()
  const pageLocation = sanitizedPageLocation(path) ?? safePath

  if (hasAnalyticsConsent()) lastGoogleDispatchedPath = path
  // Fixa a URL limpa para os próximos eventos do gtag (login, compra) não lerem document.location.
  if (!activeConfig.gtmId && typeof window.gtag === 'function' && hasAnalyticsConsent()) {
    window.gtag('set', { page_location: pageLocation, page_path: safePath })
  }
  dispatchGoogleEvent('page_view', {
    page_path: safePath,
    page_location: pageLocation,
    page_title: title || (typeof document !== 'undefined' ? document.title : ''),
  })

  // Meta Pixel + Conversions API (mesmo event_id)
  if (allowMarketing && typeof window.fbq === 'function' && activeConfig?.metaPixelId) {
    sendMetaEvent('track', 'PageView', newEventId('pv'), undefined, { path })
    lastMetaDispatchedPath = path
  }

  // TikTok Pixel
  if (allowMarketing && window.ttq && typeof window.ttq.page === 'function' && activeConfig?.tiktokPixelId) {
    window.ttq.page()
    lastTiktokDispatchedPath = path
  }

  if (pendingRegistration !== null && !isTrackingBlockedPath(currentPathname())) {
    const method = pendingRegistration
    pendingRegistration = null
    trackRegistration(method)
  }
}

/**
 * Disparo customizado de evento para Google Tag Manager / Gtag / Meta.
 */
export function trackEvent(name: string, params?: Record<string, unknown>) {
  if (typeof window === 'undefined') return

  dispatchGoogleEvent(name, params)

  if (hasMarketingConsent() && activeConfig?.metaPixelId && typeof window.fbq === 'function') {
    // Eventos livres vão só ao Pixel: o servidor aceita apenas a lista fechada da Conversions API.
    sendMetaEvent('trackCustom', name, newEventId('ev'), params, { relay: false })
  }

  if (hasMarketingConsent() && activeConfig?.tiktokPixelId && window.ttq && typeof window.ttq.track === 'function') {
    window.ttq.track(name, params)
  }
}

/**
 * Evento de permanência (`Engaged30s`…`Engaged180s`, `QualifiedVisitor`, `ReturningVisitor`),
 * chamado por `lib/engagement.ts`. Vai para todos os pixels da Meta e para a Conversions API
 * com o mesmo `event_id`, e para o GA4/GTM como evento personalizado. Devolve `false` quando o
 * Pixel ainda não pode receber (sem consentimento, sem pixel ou script carregando), para a
 * contagem tentar de novo sem marcar o evento como enviado.
 */
export function trackEngagement(name: string, params: { engaged_seconds: number; page_count: number }): boolean {
  if (typeof window === 'undefined' || !metaReady()) return false
  if (isTrackingBlockedPath(currentPathname())) return false
  sendMetaEvent('trackCustom', name, newEventId('eng'), { ...params })
  dispatchGoogleEvent(name, { ...params })
  return true
}

/**
 * Evento de Conversão: Cadastro de novo usuário concluído (`email`, `google` ou `discord`).
 * Em rota sem tags (retorno do OAuth), espera a próxima página medida.
 */
export function trackRegistration(method = 'email') {
  if (typeof window === 'undefined') return
  if (isTrackingBlockedPath(currentPathname())) {
    pendingRegistration = method
    return
  }

  dispatchGoogleEvent('sign_up', { method })

  sendMetaEvent('track', 'CompleteRegistration', newEventId('reg'), { content_name: method })

  if (hasMarketingConsent() && window.ttq && typeof window.ttq.track === 'function' && activeConfig?.tiktokPixelId) {
    window.ttq.track('CompleteRegistration', { content_name: method })
  }
}

/**
 * Evento de Engajamento: Login realizado com sucesso.
 */
export function trackLogin(method = 'password') {
  if (typeof window === 'undefined') return

  dispatchGoogleEvent('login', { method })
  sendMetaEvent('trackCustom', 'Login', newEventId('login'), { method })
}

/**
 * Evento de Intenção: clique para baixar o client/patch do jogo.
 */
export function trackDownload(fileName: string, category = 'client') {
  if (typeof window === 'undefined') return
  const name = String(fileName || '').slice(0, 120)
  dispatchGoogleEvent('file_download', { file_name: name, content_category: category })
  sendMetaEvent('trackCustom', 'DownloadClient', newEventId('dl'), { content_name: name, content_category: category })
  if (hasMarketingConsent() && window.ttq && typeof window.ttq.track === 'function' && activeConfig?.tiktokPixelId) {
    window.ttq.track('Download', { content_name: name })
  }
}

/**
 * Evento de Engajamento: voto confirmado em um topsite.
 */
export function trackVote(topsite: string) {
  if (typeof window === 'undefined') return
  const name = String(topsite || '').slice(0, 120)
  dispatchGoogleEvent('vote', { content_name: name })
  sendMetaEvent('trackCustom', 'Vote', newEventId('vote'), { content_name: name })
}

/**
 * Evento de Conversão: Início do fluxo de pagamento (Checkout aberto).
 */
export function trackInitiateCheckout(amount: number, currency = 'BRL') {
  if (typeof window === 'undefined') return

  dispatchGoogleEvent('begin_checkout', { value: amount, currency })

  sendMetaEvent('track', 'InitiateCheckout', newEventId('checkout'), { value: amount, currency })

  if (hasMarketingConsent() && window.ttq && typeof window.ttq.track === 'function' && activeConfig?.tiktokPixelId) {
    window.ttq.track('InitiateCheckout', { value: amount, currency })
  }
}

/**
 * Evento de Conversão de Alto Valor: Compra/Recarga confirmada.
 */
export function trackPurchase(payload: PurchaseTrackingPayload) {
  if (typeof window === 'undefined') return
  const currency = payload.currency || 'BRL'

  dispatchGoogleEvent('purchase', {
    transaction_id: payload.transactionId,
    value: payload.amount,
    currency,
    items: payload.items,
  })
  if (hasMarketingConsent() && !activeConfig?.gtmId && activeConfig?.googleAdsId && activeConfig.googleAdsConversionLabel && typeof window.gtag === 'function') {
    window.gtag?.('event', 'conversion', {
      send_to: `${activeConfig.googleAdsId}/${activeConfig.googleAdsConversionLabel}`,
      value: payload.amount,
      currency,
      transaction_id: payload.transactionId,
    })
  }

  // Meta Pixel (Purchase). O servidor envia a mesma compra pela Conversions API ao confirmar o
  // pagamento, com o event_id `purchase.<pedido>`; o navegador não repete pelo servidor.
  sendMetaEvent(
    'track',
    'Purchase',
    `purchase.${payload.transactionId}`,
    {
      value: payload.amount,
      currency,
      content_type: 'product',
      contents: payload.items?.map((item) => ({
        id: item.id,
        quantity: item.quantity,
        item_price: item.price,
      })),
    },
    { relay: false },
  )

  // TikTok Pixel (CompletePayment)
  if (hasMarketingConsent() && window.ttq && typeof window.ttq.track === 'function' && activeConfig?.tiktokPixelId) {
    window.ttq.track('CompletePayment', {
      value: payload.amount,
      currency,
    })
  }
}

/**
 * Para uso exclusivo em suítes de testes para resetar estado singleton.
 */
export function resetTrackingForTesting() {
  loadedGoogleKey = null
  lastGoogleDispatchedPath = null
  consentInitialized = false
  initializedMetaIds.clear()
  initializedTikTokIds.clear()
  initialized = false
  activeConfig = null
  lastDispatchedPath = null
  lastMetaDispatchedPath = null
  lastTiktokDispatchedPath = null
  deferredLoad = false
  pendingRegistration = null
  serverRelay = null
}
