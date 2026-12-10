/**
 * Política de privacidade das métricas (GTM, GA4, Ads, Meta e TikTok).
 *
 * Rotas que recebem segredos na URL (tokens de e-mail, retorno OAuth) nunca
 * disparam eventos nem carregam tags de terceiros enquanto estiverem abertas.
 * As demais rotas são enviadas sem query string e sem identificadores no caminho.
 * Helper puro: sem HTTP e sem efeitos colaterais além de `scrubSensitiveQuery`.
 */

/** Prefixos cujas páginas nunca são medidas. */
const BLOCKED_PREFIXES = ['/reset-password', '/verify-email', '/auth/callback'] as const

/** Parâmetros de URL que carregam segredos de uso único. */
export const SENSITIVE_QUERY_KEYS = ['token', 'code', 'state', 'link_token'] as const

/** Segmentos dinâmicos de rotas do painel substituídos por rótulos fixos. */
const IDENTIFIER_PATTERNS: Array<[RegExp, string]> = [
  [/^\/(panel|painel)\/accounts\/[^/]+\/[^/]+\/?$/, '/$1/accounts/:login/:charId'],
]

function pathnameOf(path: string): string {
  const cut = path.search(/[?#]/)
  const pathname = cut === -1 ? path : path.slice(0, cut)
  return pathname || '/'
}

/** Indica se a rota não pode gerar métricas nem carregar tags externas. */
export function isTrackingBlockedPath(path: string | null | undefined): boolean {
  if (!path) return false
  const pathname = pathnameOf(path)
  return BLOCKED_PREFIXES.some((prefix) => pathname === prefix || pathname.startsWith(`${prefix}/`))
}

/**
 * Converte o caminho em um nome de página seguro para métricas: remove query e
 * fragmento e troca identificadores conhecidos. Retorna `null` em rota bloqueada.
 */
export function sanitizeTrackedPath(path: string | null | undefined): string | null {
  if (isTrackingBlockedPath(path)) return null
  let pathname = pathnameOf(path || '/')
  for (const [pattern, replacement] of IDENTIFIER_PATTERNS) {
    if (pattern.test(pathname)) {
      pathname = pathname.replace(pattern, replacement)
      break
    }
  }
  return pathname
}

/** URL absoluta segura para `page_location`, ou `null` em rota bloqueada. */
export function sanitizedPageLocation(path: string | null | undefined): string | null {
  const safe = sanitizeTrackedPath(path)
  if (safe === null || typeof window === 'undefined') return safe
  return `${window.location.origin}${safe}`
}

/**
 * Lê os parâmetros sensíveis da URL atual e os remove da barra de endereço
 * (`history.replaceState`), para que histórico, tags e extensões não os vejam.
 * Os valores ficam guardados no `history.state` da entrada, então recarregar a
 * página continua funcionando. Retorna os valores encontrados (atuais ou salvos).
 */
export function scrubSensitiveQuery(keys: readonly string[] = SENSITIVE_QUERY_KEYS): Record<string, string> {
  if (typeof window === 'undefined') return {}
  const url = new URL(window.location.href)
  const state = (window.history.state ?? {}) as Record<string, unknown>
  const saved = (state.pdlScrubbed ?? {}) as Record<string, string>
  const found: Record<string, string> = { ...saved }
  let changed = false
  for (const key of keys) {
    const value = url.searchParams.get(key)
    if (value !== null) {
      found[key] = value
      url.searchParams.delete(key)
      changed = true
    }
  }
  if (changed) {
    window.history.replaceState({ ...state, pdlScrubbed: found }, '', `${url.pathname}${url.search}${url.hash}`)
  }
  return found
}

/**
 * Limpeza feita na inicialização (`main.tsx`), antes de métricas e Sentry:
 * rotas bloqueadas perdem todos os parâmetros sensíveis; as demais, só o
 * `link_token`, porque `code`/`state` podem ser legítimos em outras telas.
 */
export function scrubSensitiveQueryForCurrentPath(): Record<string, string> {
  if (typeof window === 'undefined') return {}
  return isTrackingBlockedPath(window.location.pathname)
    ? scrubSensitiveQuery(SENSITIVE_QUERY_KEYS)
    : scrubSensitiveQuery(['link_token'])
}

/** Esquece um segredo já consumido, para que recarregar a página não o reenvie. */
export function forgetSensitiveParam(key: string) {
  if (typeof window === 'undefined') return
  const state = (window.history.state ?? {}) as Record<string, unknown>
  const saved = state.pdlScrubbed as Record<string, string> | undefined
  if (!saved || !(key in saved)) return
  const rest = { ...saved }
  delete rest[key]
  window.history.replaceState({ ...state, pdlScrubbed: rest }, '')
}
