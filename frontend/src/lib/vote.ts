/** Helpers puros da página de votos: contagem regressiva e progresso do intervalo. */

/** Formata milissegundos restantes como `HH:MM:SS` (ou `Nd HH:MM:SS` acima de um dia). */
export function formatCountdown(ms: number): string {
  const total = Math.max(0, Math.ceil(ms / 1000))
  const days = Math.floor(total / 86400)
  const hours = Math.floor((total % 86400) / 3600)
  const minutes = Math.floor((total % 3600) / 60)
  const seconds = total % 60
  const clock = [hours, minutes, seconds].map((part) => String(part).padStart(2, '0')).join(':')
  return days ? `${days}d ${clock}` : clock
}

/** Milissegundos até `nextVoteAt`, ou 0 quando já liberado/ausente. */
export function remainingMs(nextVoteAt: string | null | undefined, now: number): number {
  if (!nextVoteAt) return 0
  const target = Date.parse(nextVoteAt)
  return Number.isFinite(target) ? Math.max(0, target - now) : 0
}

/** Percentual já cumprido do intervalo (0–100), para a barra de recarga do topsite. */
export function cooldownProgress(nextVoteAt: string | null | undefined, cooldownHours: number, now: number): number {
  const left = remainingMs(nextVoteAt, now)
  if (!left) return 100
  const span = Math.max(1, cooldownHours) * 3600_000
  return Math.min(100, Math.max(0, ((span - left) / span) * 100))
}

/** Diferença entre o relógio do servidor e o do navegador, para contagens corretas. */
export function clockOffset(serverTime: string | null | undefined, clientNow = Date.now()): number {
  const server = serverTime ? Date.parse(serverTime) : NaN
  return Number.isFinite(server) ? server - clientNow : 0
}

/**
 * Sigla do topsite para o cartão sem banner: ignora os prefixos "Top " e "L2" e usa as
 * maiúsculas/dígitos do nome ("L2RankZone" → "RZ", "HotServers" → "HS"), para que cartões
 * diferentes não mostrem todos "L2".
 */
export function topsiteMonogram(name: string): string {
  const core = name.trim().replace(/^top\s+/i, '').replace(/^l2[\s._-]*/i, '') || name.trim()
  const capitals = core.match(/[A-Z0-9]/g) ?? []
  if (capitals.length >= 2) return capitals.slice(0, 2).join('')
  return core.replace(/[^\p{L}\p{N}]/gu, '').slice(0, 2).toUpperCase() || '?'
}
