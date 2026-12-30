/**
 * Atribuição de campanha: guarda de onde o jogador veio (UTMs, click IDs e referrer).
 *
 * Helper puro (sem HTTP). A captura roda no bootstrap, antes de o React montar. A origem fica
 * em `sessionStorage` até existir consentimento de analytics ou marketing; com consentimento,
 * também em `localStorage`, para lembrar a primeira origem entre visitas. O envio à conta do
 * jogador é feito por `MarketingSyncBridge` via `trackingApi`.
 */

import { hasAnalyticsConsent, hasMarketingConsent } from './cookieConsent'

export const ATTRIBUTION_STORAGE_KEY = 'pdl_attribution'

const PARAM_KEYS = [
  'utm_source',
  'utm_medium',
  'utm_campaign',
  'utm_content',
  'utm_term',
  'fbclid',
  'gclid',
  'ttclid',
] as const

const MAX_VALUE_LENGTH = 200
// Click IDs não podem ser cortados nem alterados: acima do limite do servidor são descartados.
const CLICK_ID_KEYS: ReadonlySet<string> = new Set(['fbclid', 'gclid', 'ttclid'])
const MAX_CLICK_ID_LENGTH = 500
// Mesma validade do cookie `_fbc` da Meta.
const META_CLICK_MAX_AGE_MS = 90 * 24 * 60 * 60 * 1000

export interface AttributionTouch {
  utm_source: string
  utm_medium: string
  utm_campaign: string
  utm_content: string
  utm_term: string
  fbclid: string
  gclid: string
  ttclid: string
  referrer: string
  landing_path: string
  captured_at: string
}

/** Último clique em anúncio da Meta: o `fbclid` como veio na URL e quando foi visto. */
export interface MetaClick {
  fbclid: string
  captured_at: string
}

export interface AttributionState {
  first: AttributionTouch | null
  last: AttributionTouch | null
  /** Fica guardado mesmo que uma origem posterior, sem `fbclid`, vire a última. */
  click?: MetaClick
}

function emptyTouch(): AttributionTouch {
  return {
    utm_source: '',
    utm_medium: '',
    utm_campaign: '',
    utm_content: '',
    utm_term: '',
    fbclid: '',
    gclid: '',
    ttclid: '',
    referrer: '',
    landing_path: '',
    captured_at: '',
  }
}

function externalReferrer(referrer: string, currentHost: string): string {
  if (!referrer) return ''
  try {
    const url = new URL(referrer)
    if (!/^https?:$/.test(url.protocol) || url.host === currentHost) return ''
    // Sem query string: o referrer de outro site pode carregar dados pessoais.
    return `${url.protocol}//${url.host}${url.pathname}`.slice(0, 500)
  } catch {
    return ''
  }
}

/**
 * Lê UTMs, click IDs e referrer externo de uma URL. Retorna `null` quando a visita não tem
 * origem de campanha (navegação interna ou acesso direto).
 */
export function parseAttribution(href: string, referrer = '', now = new Date()): AttributionTouch | null {
  let url: URL
  try {
    url = new URL(href)
  } catch {
    return null
  }
  const touch = emptyTouch()
  let found = false
  for (const key of PARAM_KEYS) {
    const raw = (url.searchParams.get(key) || '').trim()
    const value = CLICK_ID_KEYS.has(key)
      ? (raw.length <= MAX_CLICK_ID_LENGTH ? raw : '')
      : raw.slice(0, MAX_VALUE_LENGTH)
    if (value) {
      touch[key] = value
      found = true
    }
  }
  const external = externalReferrer(referrer, url.host)
  if (external) {
    touch.referrer = external
    found = true
  }
  if (!found) return null
  touch.landing_path = url.pathname || '/'
  touch.captured_at = now.toISOString()
  return touch
}

function storages(): Storage[] {
  if (typeof window === 'undefined') return []
  const list: Storage[] = []
  try {
    list.push(window.sessionStorage)
  } catch {
    /* indisponível */
  }
  if (hasAnalyticsConsent() || hasMarketingConsent()) {
    try {
      list.push(window.localStorage)
    } catch {
      /* indisponível */
    }
  }
  return list
}

function readFrom(storage: Storage): AttributionState | null {
  try {
    const raw = storage.getItem(ATTRIBUTION_STORAGE_KEY)
    if (!raw) return null
    const parsed = JSON.parse(raw) as Partial<AttributionState>
    return { first: parsed.first ?? null, last: parsed.last ?? null, ...(parsed.click ? { click: parsed.click } : {}) }
  } catch {
    return null
  }
}

function clickOf(touch: AttributionTouch | null): MetaClick | undefined {
  return touch?.fbclid ? { fbclid: touch.fbclid, captured_at: touch.captured_at } : undefined
}

function newestClick(...clicks: Array<MetaClick | undefined>): MetaClick | undefined {
  return clicks.reduce((best, click) => (click && (!best || click.captured_at > best.captured_at) ? click : best), undefined)
}

/** Último clique da Meta ainda válido (90 dias), ou `null`. */
export function readMetaClick(now = Date.now()): MetaClick | null {
  const click = readAttribution().click
  if (!click) return null
  const age = now - Date.parse(click.captured_at)
  return Number.isFinite(age) && age <= META_CLICK_MAX_AGE_MS ? click : null
}

/** Origem com campanha (UTM ou click ID); só o referrer não conta. */
function hasCampaign(touch: AttributionTouch): boolean {
  return PARAM_KEYS.some((key) => Boolean(touch[key]))
}

function sessionHasOrigin(): boolean {
  try {
    return Boolean(readFrom(window.sessionStorage)?.last)
  } catch {
    return false
  }
}

/** Primeira e última origem conhecidas (a primeira mais antiga entre as cópias guardadas). */
export function readAttribution(): AttributionState {
  const all: AttributionState[] = []
  if (typeof window !== 'undefined') {
    for (const storage of [window.sessionStorage, window.localStorage]) {
      try {
        const state = readFrom(storage)
        if (state) all.push(state)
      } catch {
        /* indisponível */
      }
    }
  }
  const byDate = (a: AttributionTouch | null, b: AttributionTouch | null, pickOldest: boolean) => {
    if (!a) return b
    if (!b) return a
    const older = a.captured_at <= b.captured_at ? a : b
    const newer = older === a ? b : a
    return pickOldest ? older : newer
  }
  return all.reduce<AttributionState>(
    (acc, state) => {
      const click = newestClick(acc.click, state.click, clickOf(state.first), clickOf(state.last))
      return {
        first: byDate(acc.first, state.first, true),
        last: byDate(acc.last, state.last, false),
        ...(click ? { click } : {}),
      }
    },
    { first: null, last: null },
  )
}

function write(state: AttributionState) {
  const raw = JSON.stringify(state)
  for (const storage of storages()) {
    try {
      storage.setItem(ATTRIBUTION_STORAGE_KEY, raw)
    } catch {
      /* cota ou modo privado */
    }
  }
}

/**
 * Registra a origem da visita atual, preservando a primeira origem já conhecida.
 *
 * `document.referrer` não muda ao navegar na SPA nem ao recarregar, e voltar de um login
 * Google/Discord traz o referrer do provedor. Por isso, um referrer sem campanha não substitui
 * a origem que a sessão já tem.
 */
export function captureAttribution(href?: string, referrer?: string, now = new Date()): AttributionState {
  if (typeof window === 'undefined') return { first: null, last: null }
  const touch = parseAttribution(href ?? window.location.href, referrer ?? document.referrer, now)
  const current = readAttribution()
  if (!touch || (!hasCampaign(touch) && sessionHasOrigin())) {
    // Persiste no localStorage o que estava só na sessão quando o consentimento chegou.
    if (current.last) write(current)
    return current
  }
  const click = newestClick(current.click, clickOf(touch))
  const next: AttributionState = { first: current.first ?? touch, last: touch, ...(click ? { click } : {}) }
  write(next)
  return next
}

/** Remove a origem guardada no `localStorage` (consentimento revogado). */
export function forgetPersistentAttribution() {
  if (typeof window === 'undefined') return
  try {
    window.localStorage.removeItem(ATTRIBUTION_STORAGE_KEY)
  } catch {
    /* indisponível */
  }
}

/** Assinatura curta para não reenviar a mesma origem a cada render. */
export function attributionSignature(state: AttributionState): string {
  return [state.first?.captured_at ?? '', state.last?.captured_at ?? ''].join('|')
}
