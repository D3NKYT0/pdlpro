import { hasMarketingConsent } from './cookieConsent'
import { isTrackingBlockedPath, sanitizeTrackedPath } from './trackingPrivacy'

/**
 * Eventos de permanência para qualificar público (Meta Pixel + Conversions API).
 *
 * - Conta só o tempo **ativo**: aba visível, janela com foco e alguma interação (mouse, toque,
 *   tecla, rolagem) nos últimos `IDLE_TIMEOUT_MS`. Parado, em outra aba ou em outra janela, o
 *   relógio para, e volta a andar na próxima interação.
 * - O tempo soma entre as páginas da SPA e sobrevive a um recarregamento, porque fica no
 *   `sessionStorage` (vale para a sessão da aba).
 * - Cada evento sai no máximo uma vez por sessão. Sem consentimento de marketing nada é
 *   enviado; o tempo continua contando só na aba e o evento sai quando o visitante aceitar.
 * - `ReturningVisitor` compara o dia da visita com o último dia guardado no `localStorage`,
 *   que só é gravado com consentimento de marketing.
 */

export type EngagementEventName =
  | 'Engaged30s'
  | 'Engaged60s'
  | 'Engaged120s'
  | 'Engaged180s'
  | 'QualifiedVisitor'
  | 'ReturningVisitor'

export interface EngagementParams {
  engaged_seconds: number
  page_count: number
}

/** Envia o evento; devolve `false` quando não pôde enviar (sem consentimento ou pixel), para tentar de novo. */
export type EngagementEmitter = (name: EngagementEventName, params: EngagementParams) => boolean

export const ENGAGEMENT_THRESHOLDS: ReadonlyArray<{ seconds: number; event: EngagementEventName }> = [
  { seconds: 30, event: 'Engaged30s' },
  { seconds: 60, event: 'Engaged60s' },
  { seconds: 120, event: 'Engaged120s' },
  { seconds: 180, event: 'Engaged180s' },
]
export const QUALIFIED_SECONDS = 120
export const QUALIFIED_PAGES = 2
export const IDLE_TIMEOUT_MS = 30_000
export const ENGAGEMENT_SESSION_KEY = 'pdl_engagement'
export const ENGAGEMENT_VISIT_KEY = 'pdl_last_visit_day'

const TICK_MS = 1_000
// Um intervalo maior que isso (aba congelada, computador suspenso) não conta como tempo ativo.
const MAX_TICK_GAP_MS = 5_000
const MAX_PAGES = 50
const ACTIVITY_EVENTS = ['pointerdown', 'pointermove', 'keydown', 'scroll', 'wheel', 'touchstart'] as const

interface EngagementState {
  activeMs: number
  pages: string[]
  fired: EngagementEventName[]
}

let emitter: EngagementEmitter | null = null
let timer: ReturnType<typeof setInterval> | null = null
let lastTick = 0
let lastActivity = 0
let state: EngagementState = emptyState()
let removeListeners: (() => void) | null = null

function emptyState(): EngagementState {
  return { activeMs: 0, pages: [], fired: [] }
}

function readState(): EngagementState {
  try {
    const raw = window.sessionStorage.getItem(ENGAGEMENT_SESSION_KEY)
    if (!raw) return emptyState()
    const parsed = JSON.parse(raw) as Partial<EngagementState>
    return {
      activeMs: Number.isFinite(parsed.activeMs) ? Math.max(0, Number(parsed.activeMs)) : 0,
      pages: Array.isArray(parsed.pages) ? parsed.pages.filter((p): p is string => typeof p === 'string').slice(0, MAX_PAGES) : [],
      fired: Array.isArray(parsed.fired) ? (parsed.fired.filter((e) => typeof e === 'string') as EngagementEventName[]) : [],
    }
  } catch {
    return emptyState()
  }
}

function writeState() {
  try {
    window.sessionStorage.setItem(ENGAGEMENT_SESSION_KEY, JSON.stringify(state))
  } catch {
    /* armazenamento indisponível: segue só em memória */
  }
}

/** Dia local `AAAA-MM-DD`: "outro dia" segue o calendário do visitante. */
export function localDay(now = new Date()): string {
  const month = String(now.getMonth() + 1).padStart(2, '0')
  const day = String(now.getDate()).padStart(2, '0')
  return `${now.getFullYear()}-${month}-${day}`
}

function currentPath(): string {
  return typeof window === 'undefined' ? '/' : window.location.pathname || '/'
}

function isActive(now: number): boolean {
  if (typeof document !== 'undefined' && document.visibilityState === 'hidden') return false
  if (typeof document !== 'undefined' && typeof document.hasFocus === 'function' && !document.hasFocus()) return false
  if (isTrackingBlockedPath(currentPath())) return false
  return now - lastActivity < IDLE_TIMEOUT_MS
}

function params(): EngagementParams {
  return { engaged_seconds: Math.floor(state.activeMs / 1000), page_count: state.pages.length }
}

function fire(name: EngagementEventName): boolean {
  if (state.fired.includes(name) || !emitter) return false
  let sent = false
  try {
    sent = emitter(name, params())
  } catch {
    sent = false
  }
  if (sent) state.fired.push(name)
  return sent
}

function checkReturningVisitor(now: Date) {
  if (state.fired.includes('ReturningVisitor') || !hasMarketingConsent()) return
  const today = localDay(now)
  try {
    const last = window.localStorage.getItem(ENGAGEMENT_VISIT_KEY)
    if (last && last !== today) {
      // Grava o dia só depois do envio: se o pixel ainda não carregou, tenta no próximo ciclo.
      if (fire('ReturningVisitor')) window.localStorage.setItem(ENGAGEMENT_VISIT_KEY, today)
      return
    }
    if (last !== today) window.localStorage.setItem(ENGAGEMENT_VISIT_KEY, today)
  } catch {
    /* armazenamento indisponível */
  }
}

function evaluate(now: Date) {
  const before = state.fired.length
  if (hasMarketingConsent()) {
    const seconds = state.activeMs / 1000
    for (const { seconds: limit, event } of ENGAGEMENT_THRESHOLDS) {
      if (seconds >= limit) fire(event)
    }
    if (seconds >= QUALIFIED_SECONDS && state.pages.length >= QUALIFIED_PAGES) fire('QualifiedVisitor')
    checkReturningVisitor(now)
  }
  return state.fired.length !== before
}

/** Avança o relógio. Exportado para testes; em produção roda a cada segundo. */
export function engagementTick(nowMs = Date.now()) {
  const gap = nowMs - lastTick
  lastTick = nowMs
  let changed = false
  if (gap > 0 && gap <= MAX_TICK_GAP_MS && isActive(nowMs)) {
    state.activeMs += gap
    changed = true
  }
  if (evaluate(new Date(nowMs))) changed = true
  if (changed) writeState()
}

/** Registra uma interação do visitante (mantém o relógio andando). */
export function noteEngagementActivity(nowMs = Date.now()) {
  lastActivity = nowMs
}

/** Registra a página atual (sem query string) para o `QualifiedVisitor`. */
export function noteEngagementPage(path: string) {
  if (typeof window === 'undefined' || isTrackingBlockedPath(path)) return
  const safe = sanitizeTrackedPath(path)
  if (safe === null) return
  noteEngagementActivity()
  if (state.pages.includes(safe) || state.pages.length >= MAX_PAGES) return
  state.pages.push(safe)
  writeState()
}

/** Liga a contagem. Chamar uma vez, dentro do roteador. Devolve a função que desliga. */
export function startEngagementTracking(send: EngagementEmitter): () => void {
  if (typeof window === 'undefined') return () => {}
  emitter = send
  if (timer !== null) return stopEngagementTracking
  state = readState()
  const now = Date.now()
  lastTick = now
  lastActivity = now

  let lastActivityMark = 0
  const onActivity = () => {
    const at = Date.now()
    // Eventos como `pointermove` chegam aos montes: guarda no máximo um por segundo.
    if (at - lastActivityMark < 1_000) return
    lastActivityMark = at
    noteEngagementActivity(at)
  }
  const onVisibility = () => {
    const at = Date.now()
    if (document.visibilityState === 'visible') {
      // Voltar para a aba recomeça a contagem sem somar o tempo em que ela ficou escondida.
      lastTick = at
      noteEngagementActivity(at)
    } else {
      engagementTick(at)
    }
  }
  const onHide = () => engagementTick()
  // Sem foco (outra janela ou app), o relógio para; ao voltar, recomeça sem somar a ausência.
  const onBlur = () => engagementTick()
  const onFocus = () => {
    lastTick = Date.now()
  }

  for (const name of ACTIVITY_EVENTS) window.addEventListener(name, onActivity, { passive: true })
  document.addEventListener('visibilitychange', onVisibility)
  window.addEventListener('pagehide', onHide)
  window.addEventListener('blur', onBlur)
  window.addEventListener('focus', onFocus)
  removeListeners = () => {
    for (const name of ACTIVITY_EVENTS) window.removeEventListener(name, onActivity)
    document.removeEventListener('visibilitychange', onVisibility)
    window.removeEventListener('pagehide', onHide)
    window.removeEventListener('blur', onBlur)
    window.removeEventListener('focus', onFocus)
  }
  timer = setInterval(() => engagementTick(), TICK_MS)
  evaluate(new Date(now))
  return stopEngagementTracking
}

export function stopEngagementTracking() {
  if (timer !== null) clearInterval(timer)
  timer = null
  removeListeners?.()
  removeListeners = null
}

/** Apaga o dia da última visita (consentimento de marketing recusado ou revogado). */
export function forgetEngagementVisit() {
  if (typeof window === 'undefined') return
  try {
    window.localStorage.removeItem(ENGAGEMENT_VISIT_KEY)
  } catch {
    /* indisponível */
  }
}

export function resetEngagementForTesting() {
  stopEngagementTracking()
  emitter = null
  state = emptyState()
  lastTick = 0
  lastActivity = 0
}
