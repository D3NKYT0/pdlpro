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

export interface AttributionState {
  first: AttributionTouch | null
  last: AttributionTouch | null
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
    const value = (url.searchParams.get(key) || '').trim().slice(0, MAX_VALUE_LENGTH)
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
    return { first: parsed.first ?? null, last: parsed.last ?? null }
  } catch {
    return null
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
    (acc, state) => ({ first: byDate(acc.first, state.first, true), last: byDate(acc.last, state.last, false) }),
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

/** Registra a origem da visita atual, preservando a primeira origem já conhecida. */
export function captureAttribution(href?: string, referrer?: string, now = new Date()): AttributionState {
  if (typeof window === 'undefined') return { first: null, last: null }
  const touch = parseAttribution(href ?? window.location.href, referrer ?? document.referrer, now)
  const current = readAttribution()
  if (!touch) {
    // Persiste no localStorage o que estava só na sessão quando o consentimento chegou.
    if (current.last) write(current)
    return current
  }
  const next = { first: current.first ?? touch, last: touch }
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
