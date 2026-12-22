/**
 * Campos de `next` que diferem do `baseline` carregado do servidor.
 *
 * Telas que editam parte de uma configuração compartilhada enviam só o que o usuário
 * alterou: assim, dois administradores salvando campos diferentes não se sobrescrevem.
 * A comparação é estrutural (objetos e listas aninhados contam como um campo). Sem
 * baseline, devolve `next` inteiro.
 */
export function changedFields<T extends object>(baseline: Partial<T> | null | undefined, next: T): Partial<T> {
  if (!baseline) return { ...next }
  const changed: Partial<T> = {}
  for (const key of Object.keys(next) as (keyof T)[]) {
    if (stableJson(next[key]) !== stableJson(baseline[key])) changed[key] = next[key]
  }
  return changed
}

function stableJson(value: unknown): string {
  return JSON.stringify(value, (_key, item: unknown) => {
    if (item && typeof item === 'object' && !Array.isArray(item)) {
      return Object.fromEntries(Object.entries(item as Record<string, unknown>).sort(([a], [b]) => a.localeCompare(b)))
    }
    return item
  }) ?? 'undefined'
}
