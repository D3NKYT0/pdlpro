import type { ThemeLayout } from '../services/api'

export const THEME = '/theme/default'

let runtimeAssets: Record<string, string> = {}

const LAYOUT_STYLE_KEYS = [
  '--panel-sidebar-width',
  '--panel-shell-gap',
  '--panel-shell-pad-y',
  '--panel-shell-pad-x',
  '--panel-shell-pad-bottom',
  '--panel-sidebar-gap',
  '--panel-radius',
  '--public-header-height',
  '--public-container-width',
] as const

const SURFACE_STYLE_KEYS = [
  '--theme-button-primary',
  '--theme-button-secondary',
  '--theme-button-tab',
  '--theme-art-bg-1',
  '--theme-art-bg-2',
  '--theme-art-bg-3',
  '--theme-art-bg-4',
  '--theme-art-bg-5',
  '--theme-art-wallet-promo',
  '--theme-art-games-box-common',
  '--theme-art-games-box-common-ajar',
  '--theme-art-games-box-common-open',
  '--theme-art-games-box-rare',
  '--theme-art-games-box-rare-ajar',
  '--theme-art-games-box-rare-open',
  '--theme-art-games-box-epic',
  '--theme-art-games-box-epic-ajar',
  '--theme-art-games-box-epic-open',
  '--theme-art-games-box-legendary',
  '--theme-art-games-box-legendary-ajar',
  '--theme-art-games-box-legendary-open',
  '--theme-art-games-fishing',
  '--theme-art-games-fish-lambari',
  '--theme-art-games-fish-tilapia',
  '--theme-art-games-fish-traira',
  '--theme-art-games-fish-dourado',
  '--theme-art-games-fish-tucunare',
  '--theme-art-games-fish-tambaqui',
  '--theme-art-games-fish-piraiba',
  '--theme-art-games-fish-surubim',
  '--theme-art-games-fish-pirarucu',
  '--theme-art-games-fish-koi',
  '--theme-art-games-fish-boiuna',
  '--theme-art-games-fish-serafim',
  '--theme-art-games-monster',
  '--theme-art-games-monster-keltir',
  '--theme-art-games-monster-wolf',
  '--theme-art-games-monster-goblin',
  '--theme-art-games-monster-orc',
  '--theme-art-games-monster-lizardman',
  '--theme-art-games-monster-ant',
  '--theme-art-games-monster-werewolf',
  '--theme-art-games-monster-ogre',
  '--theme-art-games-monster-drake',
  '--theme-art-games-monster-death-knight',
  '--theme-art-games-monster-queen-ant',
  '--theme-art-games-sword-0',
  '--theme-art-games-sword-1',
  '--theme-art-games-sword-2',
  '--theme-art-games-sword-3',
  '--theme-art-games-sword-4',
  '--theme-art-games-sword-5',
  '--theme-art-games-sword-6',
  '--theme-art-games-sword-7',
  '--theme-art-games-sword-8',
  '--theme-art-games-sword-9',
  '--theme-art-games-sword-10',
  '--theme-art-games-rod-1',
  '--theme-art-games-rod-2',
  '--theme-art-games-rod-3',
  '--theme-art-games-rod-4',
  '--theme-art-games-rod-5',
  '--theme-art-games-rod-6',
  '--theme-art-games-rod-7',
  '--theme-art-games-rod-8',
  '--theme-art-games-rod-9',
  '--theme-art-games-rod-10',
  '--theme-art-shop-hall',
  '--theme-art-shop-crate',
  '--theme-art-shop-coins',
  '--theme-art-panel-level',
  '--theme-art-panel-wallet',
  '--theme-art-panel-chips',
  '--theme-art-panel-bag',
  '--theme-art-panel-characters',
  '--theme-art-panel-accounts',
  '--theme-art-panel-achievements',
  '--theme-art-panel-security',
  '--theme-art-panel-profile',
  '--theme-art-panel-inventory',
  '--theme-art-panel-shop',
  '--theme-art-panel-games',
  '--theme-art-panel-admin',
  '--tpl-art-hero',
  '--tpl-art-cta',
] as const

const GAME_ART = {
  '--theme-art-games-box-common': 'games/box-common.webp',
  '--theme-art-games-box-common-ajar': 'games/box-common-ajar.webp',
  '--theme-art-games-box-common-open': 'games/box-common-open.webp',
  '--theme-art-games-box-rare': 'games/box-rare.webp',
  '--theme-art-games-box-rare-ajar': 'games/box-rare-ajar.webp',
  '--theme-art-games-box-rare-open': 'games/box-rare-open.webp',
  '--theme-art-games-box-epic': 'games/box-epic.webp',
  '--theme-art-games-box-epic-ajar': 'games/box-epic-ajar.webp',
  '--theme-art-games-box-epic-open': 'games/box-epic-open.webp',
  '--theme-art-games-box-legendary': 'games/box-legendary.webp',
  '--theme-art-games-box-legendary-ajar': 'games/box-legendary-ajar.webp',
  '--theme-art-games-box-legendary-open': 'games/box-legendary-open.webp',
  '--theme-art-games-fishing': 'games/fishing-pond.webp',
  '--theme-art-games-fish-lambari': 'games/fish-lambari.webp',
  '--theme-art-games-fish-tilapia': 'games/fish-tilapia.webp',
  '--theme-art-games-fish-traira': 'games/fish-traira.webp',
  '--theme-art-games-fish-dourado': 'games/fish-dourado.webp',
  '--theme-art-games-fish-tucunare': 'games/fish-tucunare.webp',
  '--theme-art-games-fish-tambaqui': 'games/fish-tambaqui.webp',
  '--theme-art-games-fish-piraiba': 'games/fish-piraiba.webp',
  '--theme-art-games-fish-surubim': 'games/fish-surubim.webp',
  '--theme-art-games-fish-pirarucu': 'games/fish-pirarucu.webp',
  '--theme-art-games-fish-koi': 'games/fish-koi.webp',
  '--theme-art-games-fish-boiuna': 'games/fish-boiuna.webp',
  '--theme-art-games-fish-serafim': 'games/fish-serafim.webp',
  '--theme-art-games-monster': 'games/monster-default.webp',
  '--theme-art-games-monster-keltir': 'games/monster-keltir.webp',
  '--theme-art-games-monster-wolf': 'games/monster-wolf.webp',
  '--theme-art-games-monster-goblin': 'games/monster-goblin.webp',
  '--theme-art-games-monster-orc': 'games/monster-orc.webp',
  '--theme-art-games-monster-lizardman': 'games/monster-lizardman.webp',
  '--theme-art-games-monster-ant': 'games/monster-ant.webp',
  '--theme-art-games-monster-werewolf': 'games/monster-werewolf.webp',
  '--theme-art-games-monster-ogre': 'games/monster-ogre.webp',
  '--theme-art-games-monster-drake': 'games/monster-drake.webp',
  '--theme-art-games-monster-death-knight': 'games/monster-death-knight.webp',
  '--theme-art-games-monster-queen-ant': 'games/monster-queen-ant.webp',
  '--theme-art-games-sword-0': 'games/sword-0.webp',
  '--theme-art-games-sword-1': 'games/sword-1.webp',
  '--theme-art-games-sword-2': 'games/sword-2.webp',
  '--theme-art-games-sword-3': 'games/sword-3.webp',
  '--theme-art-games-sword-4': 'games/sword-4.webp',
  '--theme-art-games-sword-5': 'games/sword-5.webp',
  '--theme-art-games-sword-6': 'games/sword-6.webp',
  '--theme-art-games-sword-7': 'games/sword-7.webp',
  '--theme-art-games-sword-8': 'games/sword-8.webp',
  '--theme-art-games-sword-9': 'games/sword-9.webp',
  '--theme-art-games-sword-10': 'games/sword-10.webp',
  '--theme-art-games-rod-1': 'games/rod-1.webp',
  '--theme-art-games-rod-2': 'games/rod-2.webp',
  '--theme-art-games-rod-3': 'games/rod-3.webp',
  '--theme-art-games-rod-4': 'games/rod-4.webp',
  '--theme-art-games-rod-5': 'games/rod-5.webp',
  '--theme-art-games-rod-6': 'games/rod-6.webp',
  '--theme-art-games-rod-7': 'games/rod-7.webp',
  '--theme-art-games-rod-8': 'games/rod-8.webp',
  '--theme-art-games-rod-9': 'games/rod-9.webp',
  '--theme-art-games-rod-10': 'games/rod-10.webp',
} as const

const SHOP_ART = {
  '--theme-art-shop-hall': 'shop/hall.png',
  '--theme-art-shop-crate': 'shop/crate.png',
  '--theme-art-shop-coins': 'shop/coins.png',
} as const

const PANEL_ART = {
  '--theme-art-panel-level': 'panel/summary-level.jpg',
  '--theme-art-panel-wallet': 'panel/summary-wallet.jpg',
  '--theme-art-panel-chips': 'panel/summary-chips.jpg',
  '--theme-art-panel-bag': 'panel/summary-bag.jpg',
  '--theme-art-panel-characters': 'panel/summary-characters.jpg',
  '--theme-art-panel-accounts': 'panel/summary-accounts.jpg',
  '--theme-art-panel-achievements': 'panel/summary-achievements.jpg',
  '--theme-art-panel-security': 'panel/summary-security.jpg',
  '--theme-art-panel-profile': 'panel/shortcut-profile.jpg',
  '--theme-art-panel-inventory': 'panel/shortcut-inventory.jpg',
  '--theme-art-panel-shop': 'panel/shortcut-shop.jpg',
  '--theme-art-panel-games': 'panel/shortcut-games.jpg',
  '--theme-art-panel-admin': 'panel/shortcut-admin.jpg',
} as const

const DENSITY_PRESETS = {
  compact: {
    gap: '18px',
    padY: '14px',
    padX: '18px',
    padBottom: '28px',
    sidebarGap: '12px',
  },
  comfortable: {
    gap: '28px',
    padY: '22px',
    padX: '28px',
    padBottom: '42px',
    sidebarGap: '18px',
  },
  spacious: {
    gap: '36px',
    padY: '28px',
    padX: '36px',
    padBottom: '52px',
    sidebarGap: '24px',
  },
} as const

/** Atualiza somente aliases declarados pelo pacote. Assets ausentes continuam no default. */
export function configureRuntimeTheme(assets: Record<string, string> = {}) {
  runtimeAssets = { ...assets }
}

export function themeAsset(path: string) {
  const normalized = path.replace(/^\//, '')
  return runtimeAssets[normalized] || `${THEME}/${normalized}`
}

export function themeImage(path: string) {
  return themeAsset(`images/${path.replace(/^\//, '')}`)
}

/** Castelo/hero da landing: `hero-bg.jpg` nos pacotes club; senão `bg/1.png` do Classic. */
export function themeLandingHeroImage() {
  if (runtimeAssets['images/hero-bg.jpg']) {
    return themeImage('hero-bg.jpg')
  }
  return themeImage('bg/1.png')
}

export function themeVideo(path: string) {
  return themeAsset(`videos/${path.replace(/^\//, '')}`)
}

/** Folhas estruturais em `/theme/public` e `/theme/pages`; pacotes remapam via `assets`. */
const BUILD_STAMP = typeof __PDL_BUILD_STAMP__ === 'string' ? __PDL_BUILD_STAMP__ : ''

/**
 * Acrescenta `?v=<build>` às folhas embutidas em `/theme/`. Elas vivem em `public/`, sem hash
 * do Vite, e CDNs como o Cloudflare as guardam por horas: sem o carimbo, um update mostrava
 * telas novas (ex.: votos) com o CSS antigo. Pacotes ZIP já usam URL com versão em `/media/`.
 */
export function withBuildStamp(href: string, stamp: string = BUILD_STAMP) {
  if (!stamp || !href.startsWith('/theme/')) return href
  return `${href}${href.includes('?') ? '&' : '?'}v=${encodeURIComponent(stamp)}`
}

export function themeStylesheet(logicalPath: string, builtinFallback: string) {
  return runtimeAssets[logicalPath] || withBuildStamp(builtinFallback)
}

function cssUrl(path: string) {
  return `url(${JSON.stringify(path)})`
}

function clearThemeStyleVars(target: CSSStyleDeclaration) {
  for (const key of [...LAYOUT_STYLE_KEYS, ...SURFACE_STYLE_KEYS]) {
    target.removeProperty(key)
  }
}

/**
 * Injeta texturas e knobs de layout como custom properties no `html`.
 * Pacotes sem `layout` ficam equivalentes ao default visual, com assets remapeados.
 */
export function applyThemeSurfaceVars(layout?: ThemeLayout | null) {
  const root = document.documentElement
  const style = root.style
  clearThemeStyleVars(style)

  const buttonPrimary = layout?.surfaces?.buttonPrimary ?? 'images/button/1.png'
  const buttonSecondary = layout?.surfaces?.buttonSecondary ?? 'images/button/2.png'
  const buttonTab = layout?.surfaces?.buttonTab ?? 'images/button/3.png'
  style.setProperty('--theme-button-primary', cssUrl(themeAsset(buttonPrimary)))
  style.setProperty('--theme-button-secondary', cssUrl(themeAsset(buttonSecondary)))
  style.setProperty('--theme-button-tab', cssUrl(themeAsset(buttonTab)))
  style.setProperty('--theme-art-bg-1', cssUrl(themeImage('bg/1.png')))
  style.setProperty('--theme-art-bg-2', cssUrl(themeImage('bg/2.jpg')))
  style.setProperty('--theme-art-bg-3', cssUrl(themeImage('bg/3.jpg')))
  style.setProperty('--theme-art-bg-4', cssUrl(themeImage('bg/4.jpg')))
  style.setProperty('--theme-art-bg-5', cssUrl(themeImage('bg/5.jpg')))
  style.setProperty('--tpl-art-hero', cssUrl(themeImage('bg/5.jpg')))
  style.setProperty('--tpl-art-cta', cssUrl(themeAsset('images/cta-banner.jpg')))
  style.setProperty('--theme-art-wallet-promo', cssUrl(themeImage('bg/wallet-promo-banner.png')))
  for (const [key, path] of Object.entries({ ...GAME_ART, ...SHOP_ART, ...PANEL_ART })) {
    style.setProperty(key, cssUrl(themeImage(path)))
  }

  const density = layout?.panel?.density ?? 'comfortable'
  root.dataset.panelDensity = density
  const preset = DENSITY_PRESETS[density]
  style.setProperty('--panel-shell-gap', preset.gap)
  style.setProperty('--panel-shell-pad-y', preset.padY)
  style.setProperty('--panel-shell-pad-x', preset.padX)
  style.setProperty('--panel-shell-pad-bottom', preset.padBottom)
  style.setProperty('--panel-sidebar-gap', preset.sidebarGap)

  if (layout?.panel?.sidebarWidth != null) {
    style.setProperty('--panel-sidebar-width', `${layout.panel.sidebarWidth}px`)
  }
  if (layout?.panel?.radius != null) {
    style.setProperty('--panel-radius', `${layout.panel.radius}px`)
  }
  if (layout?.public?.headerHeight != null) {
    style.setProperty('--public-header-height', `${layout.public.headerHeight}px`)
  }
  if (layout?.public?.containerWidth != null) {
    style.setProperty('--public-container-width', `${layout.public.containerWidth}px`)
  }
}

/** Slots de landing no Classic: recortes do tema original, sem trocar logo ou brasão. */
export function applyClassicLayoutArt(themeId: string, templateId: string | null) {
  const style = document.documentElement.style
  if (themeId !== 'default' || !templateId) return
  style.setProperty('--tpl-art-hero', cssUrl(themeAsset(`images/bg/${templateId}-hero.webp`)))
  style.setProperty('--tpl-art-cta', cssUrl(themeAsset(`images/bg/${templateId}-cta.webp`)))
}

function publicThemeStyles(): string[] {
  return [
    themeStylesheet(
      'vendor/font-awesome.css',
      'https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.5.0/css/all.min.css',
    ),
    themeStylesheet(
      'vendor/fonts-public.css',
      'https://fonts.googleapis.com/css2?family=Source+Sans+Pro:wght@200;300;400;600;700;900&family=Orbitron:wght@600&display=swap',
    ),
    withBuildStamp(themeAsset('css/font/stylesheet.css')),
    withBuildStamp(themeAsset('css/font.css')),
    withBuildStamp(themeAsset('css/main.css')),
    withBuildStamp(themeAsset('css/media.css')),
    withBuildStamp(themeAsset('css/index.css')),
    themeStylesheet('css/public/layout.css', '/theme/public/css/layout.css'),
    themeStylesheet('css/public/index-carousel.css', '/theme/public/css/index-carousel.css'),
    themeStylesheet('css/public/news.css', '/theme/public/css/news.css'),
    themeStylesheet('css/public/faq.css', '/theme/public/css/faq.css'),
    themeStylesheet('css/public/terms.css', '/theme/public/css/terms.css'),
    themeStylesheet('css/pages/home-extras.css', '/theme/pages/home-extras.css'),
    themeStylesheet('css/pages/public-pages.css', '/theme/pages/public-pages.css'),
    themeStylesheet('css/pages/news-page.css', '/theme/pages/news-page.css'),
    themeStylesheet('css/pages/faq-page.css', '/theme/pages/faq-page.css'),
    themeStylesheet('css/pages/news-detail.css', '/theme/pages/news-detail.css'),
    themeStylesheet('css/pages/extras.css', '/theme/pages/extras.css'),
    themeStylesheet('css/pages/info-page.css', '/theme/pages/info-page.css'),
    themeStylesheet('css/pages/info-guide.css', '/theme/pages/info-guide.css'),
    themeStylesheet('css/pages/rankings-page.css', '/theme/pages/rankings-page.css'),
    themeStylesheet('css/pages/auth.css', '/theme/pages/auth.css'),
    themeStylesheet('css/pages/coming-soon.css', '/theme/pages/coming-soon.css'),
    themeStylesheet('css/pages/coming-soon-memories.css', '/theme/pages/coming-soon-memories.css'),
    themeStylesheet('css/pages/club.css', '/theme/pages/club.css'),
    themeStylesheet('css/pages/templates.css', '/theme/pages/templates.css'),
  ]
}

function panelThemeStyles(): string[] {
  return [
    themeStylesheet(
      'vendor/fonts-panel.css',
      'https://fonts.googleapis.com/css2?family=Source+Sans+Pro:wght@200;300;400;600;700;900&display=swap',
    ),
    withBuildStamp(themeAsset('css/font/stylesheet.css')),
    withBuildStamp(themeAsset('css/font.css')),
    themeStylesheet('css/pages/panel.css', '/theme/pages/panel.css'),
    /* Banner/gate legais também no painel (mesmo contrato remapeável do público). */
    themeStylesheet('css/public/terms.css', '/theme/public/css/terms.css'),
  ]
}

/** Lista pública resolvida após `configureRuntimeTheme` (assets remapeáveis). */
export const PUBLIC_THEME_STYLES = {
  get length() {
    return publicThemeStyles().length
  },
  map<T>(callback: (href: string, index: number, array: string[]) => T): T[] {
    return publicThemeStyles().map(callback)
  },
}

/** Lista do painel resolvida após `configureRuntimeTheme` (assets remapeáveis). */
export const PANEL_THEME_STYLES = {
  get length() {
    return panelThemeStyles().length
  },
  map<T>(callback: (href: string, index: number, array: string[]) => T): T[] {
    return panelThemeStyles().map(callback)
  },
}

export const ROUTE_THEME_STYLES: Array<{ test: (path: string) => boolean; href: string }> = []
