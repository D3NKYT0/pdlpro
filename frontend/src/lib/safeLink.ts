/**
 * Destinos aceitos para links vindos do CMS (banners): caminho interno ou http(s).
 * Recusa `javascript:`, `data:`, `//host`, barras invertidas e caracteres de
 * controle. O backend já exige `/caminho` ou `https://` ao salvar; esta checagem
 * protege também registros antigos.
 */
export type SafeLink = { href: string; external: boolean }

export function safeNavigationLink(raw: string | null | undefined): SafeLink | null {
  const value = (raw ?? '').trim()
  if (!value) return null
  if (/[\u0000-\u001f\u007f\s\\]/.test(value)) return null
  if (value.startsWith('/')) return value.startsWith('//') ? null : { href: value, external: false }
  try {
    const url = new URL(value)
    if ((url.protocol === 'https:' || url.protocol === 'http:') && url.hostname) {
      return { href: url.href, external: true }
    }
  } catch {
    return null
  }
  return null
}
