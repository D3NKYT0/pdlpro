import type {
  ApiTheme, ThemeClassicHomeFeature, ThemeSiteNavItem, ThemeClassicHomeLink, ThemeClassicHomeSection, ThemeClassicRankingTab,
  ThemeInfoGuideCategory, ThemeMemoryScene,
} from '../services/api'

/** Estilos de página opcionais declarados pelo tema; sem declaração a página clássica continua. */

export type InfoGuideStyle = {
  categories: ThemeInfoGuideCategory[]
  heroImage: string | null
}

export type ComingSoonMemoriesStyle = {
  scenes: ThemeMemoryScene[]
  timeZone: string | null
  background: string | null
  autoplay: 'respect-motion' | 'always'
}

/**
 * `pages.comingSoon.placement: "home"`: com o Coming Soon ligado, `/` abre a home clássica
 * com a contagem da abertura no lugar da página dedicada. Vale só para a home clássica
 * (sem renderer nem template de catálogo), que é onde a faixa existe.
 */
export function launchCountdownOnHome(
  theme: Pick<ApiTheme, 'pages' | 'presentation' | 'selected_template'> | null | undefined,
): boolean {
  if (theme?.pages?.comingSoon?.placement !== 'home') return false
  return !theme.selected_template && !theme.presentation?.renderer
}

export const CLASSIC_HOME_SECTIONS: readonly ThemeClassicHomeSection[] = ['features', 'wiki', 'clans', 'rankings', 'trailer', 'community']
export const CLASSIC_RANKING_TABS: readonly ThemeClassicRankingTab[] = ['pvp', 'pk', 'adena', 'clans', 'level', 'olympiad']

export type ClassicHomeStyle = {
  emblem: boolean
  align: 'center' | 'start'
  /** `null` mantém os botões padrão (Baixar / Criar conta). */
  actions: ThemeClassicHomeLink[] | null
  /** `null` mantém os três destaques padrão. */
  features: ThemeClassicHomeFeature[] | null
  sections: ThemeClassicHomeSection[]
  rankingTabs: ThemeClassicRankingTab[]
}

/** `https://` abre fora do site; o resto é rota interna. O backend já recusa outros esquemas. */
export function isExternalThemeLink(to: string) {
  return to.startsWith('https://')
}

function known<T extends string>(values: readonly T[], list: unknown): T[] | null {
  if (!Array.isArray(list)) return null
  const picked = [...new Set(list.filter((value): value is T => values.includes(value as T)))]
  return picked.length ? picked : null
}

/** Ajustes da home clássica declarados em `pages.home`; sem declaração, tudo como no core. */
export function classicHomeStyle(theme: Pick<ApiTheme, 'pages'> | null | undefined): ClassicHomeStyle {
  const home = theme?.pages?.home
  const actions = (home?.actions ?? []).filter((item) => item.id && item.to).slice(0, 3)
  const features = (home?.features ?? []).filter((item) => item.id && item.to && item.asset).slice(0, 3)
  return {
    emblem: home?.hero?.emblem !== false,
    align: home?.hero?.align === 'start' ? 'start' : 'center',
    actions: actions.length ? actions : null,
    features: features.length ? features : null,
    sections: known(CLASSIC_HOME_SECTIONS, home?.sections) ?? [...CLASSIC_HOME_SECTIONS],
    rankingTabs: known(CLASSIC_RANKING_TABS, home?.rankingTabs) ?? [...CLASSIC_RANKING_TABS],
  }
}

export function infoGuideStyle(theme: Pick<ApiTheme, 'pages'> | null | undefined): InfoGuideStyle | null {
  const info = theme?.pages?.info
  if (info?.style !== 'guide') return null
  const categories = (info.categories ?? []).filter((category) => category.id && category.items?.length)
  if (!categories.length) return null
  return { categories, heroImage: info.heroImage || null }
}

export function comingSoonMemoriesStyle(
  theme: Pick<ApiTheme, 'pages'> | null | undefined,
): ComingSoonMemoriesStyle | null {
  const comingSoon = theme?.pages?.comingSoon
  if (comingSoon?.style !== 'memories') return null
  const scenes = (comingSoon.scenes ?? []).filter((scene) => scene.id && scene.asset)
  if (!scenes.length) return null
  return {
    scenes,
    timeZone: comingSoon.timeZone || null,
    background: comingSoon.background || null,
    autoplay: comingSoon.autoplay === 'always' ? 'always' : 'respect-motion',
  }
}

export type ComingSoonOptions = {
  /** `null` mantém Entrar/Downloads; lista vazia esconde os botões. */
  actions: ThemeClassicHomeLink[] | null
  precision: 'days' | 'hours' | 'mins' | 'secs'
  openBannerHours: number
}

const PRECISIONS = ['days', 'hours', 'mins', 'secs'] as const

/** Botões, precisão do relógio e aviso pós-abertura declarados em `pages.comingSoon`. */
export function comingSoonOptions(theme: Pick<ApiTheme, 'pages'> | null | undefined): ComingSoonOptions {
  const comingSoon = theme?.pages?.comingSoon
  const actions = Array.isArray(comingSoon?.actions)
    ? comingSoon.actions.filter((item) => item.id && item.to).slice(0, 3)
    : null
  const hours = Number(comingSoon?.openBannerHours ?? 0)
  return {
    actions,
    precision: PRECISIONS.find((value) => value === comingSoon?.precision) ?? 'secs',
    openBannerHours: Number.isFinite(hours) ? Math.min(72, Math.max(0, Math.floor(hours))) : 0,
  }
}

export type SiteChrome = {
  hiddenNav: ReadonlySet<ThemeSiteNavItem>
  extraNav: ThemeClassicHomeLink[]
  notice: { id: string; to: string | null; until: number | null } | null
  footerSocials: boolean
}

/** Menu, aviso e rodapé do site público clássico declarados em `pages.site`. */
export function siteChrome(theme: Pick<ApiTheme, 'pages'> | null | undefined): SiteChrome {
  const site = theme?.pages?.site
  const notice = site?.notice
  const until = notice?.until ? Date.parse(notice.until) : NaN
  return {
    hiddenNav: new Set(Array.isArray(site?.nav?.hide) ? site.nav.hide : []),
    extraNav: (Array.isArray(site?.nav?.extra) ? site.nav.extra : []).filter((item) => item.id && item.to).slice(0, 4),
    notice: notice?.id ? { id: notice.id, to: notice.to || null, until: Number.isFinite(until) ? until : null } : null,
    footerSocials: site?.footer?.socials === true,
  }
}

/** Trilha da Coming Soon declarada pelo tema, independente do estilo da página. */
export function comingSoonMusic(theme: Pick<ApiTheme, 'pages'> | null | undefined): string | null {
  return theme?.pages?.comingSoon?.music || null
}

/** Âncoras fixas do estilo `guide`; independentes do idioma. */
export const INFO_GUIDE_ANCHORS = {
  root: 'geral',
  content: 'guide-content',
  rates: 'rates',
  menu: 'features',
  start: 'comecar',
} as const

export type InfoGuideHashTarget = {
  /** Categoria a selecionar; `null` mantém a seleção atual. */
  category: string | null
  /** Âncora (sem prefixo) para rolar; `null` não rola. */
  anchor: string | null
}

/**
 * Converte o hash da URL no estado do guia, preservando links antigos da /info
 * (`#geral`, `#rates`, `#features`, `#comecar`) e os aliases declarados pelo tema.
 */
export function resolveInfoGuideHash(rawHash: string, categories: ThemeInfoGuideCategory[]): InfoGuideHashTarget {
  let hash: string
  try {
    hash = decodeURIComponent(rawHash.replace(/^#/, '')).trim()
  } catch {
    return { category: null, anchor: null }
  }
  const first = categories[0]?.id ?? null
  if (!hash) return { category: null, anchor: null }
  const matched = categories.find((category) => category.id === hash || category.aliases?.includes(hash))
  if (matched) return { category: matched.id, anchor: INFO_GUIDE_ANCHORS.content }
  if (hash === INFO_GUIDE_ANCHORS.root) return { category: first, anchor: INFO_GUIDE_ANCHORS.content }
  if (hash === INFO_GUIDE_ANCHORS.menu) return { category: first, anchor: INFO_GUIDE_ANCHORS.menu }
  if (hash === INFO_GUIDE_ANCHORS.rates || hash === INFO_GUIDE_ANCHORS.start) return { category: null, anchor: hash }
  return { category: null, anchor: null }
}

export type GuideRate = { id: 'xpSp' | 'xp' | 'sp' | 'adena' | 'drop' | 'spoil'; value: string }

/** Faixa de rates: EXP e SP dividem o indicador quando o valor configurado é o mesmo. */
export function guideRates(rates: Record<string, string> | null | undefined): GuideRate[] {
  const value = (key: string) => String(rates?.[key] ?? '').trim()
  const items: GuideRate[] = []
  const xp = value('xp')
  const sp = value('sp')
  if (xp && xp === sp) {
    items.push({ id: 'xpSp', value: xp })
  } else {
    if (xp) items.push({ id: 'xp', value: xp })
    if (sp) items.push({ id: 'sp', value: sp })
  }
  for (const key of ['adena', 'drop', 'spoil'] as const) {
    const configured = value(key)
    if (configured) items.push({ id: key, value: configured })
  }
  return items
}
