import { request } from '../infra/http'

export interface ThemeNavigationItem {
  label: string
  to: string
}

export interface ThemeFeatureItem {
  title: string
  description: string
  asset: string
}

export interface ThemeRankingTab {
  id: string
  label: string
  kind: 'pvp' | 'pk' | 'clans' | 'level' | 'adena' | 'online'
}

import {
  THEME_CATALOG_IDS,
  THEME_RENDERER_ALIASES,
  type ThemeCatalogId,
  type ThemeRendererAlias,
  type ThemeRendererId,
} from '../../theme/templates/ids'

export type ThemeHomeSection = 'hero' | 'stats' | 'features' | 'pillars' | 'ranking' | 'cta' | 'news'

export { THEME_CATALOG_IDS, THEME_RENDERER_ALIASES }
export type { ThemeCatalogId, ThemeRendererAlias, ThemeRendererId }

export type ThemeStatKind = 'online' | 'chronicle' | 'rates' | 'status' | 'custom'

export interface ThemeStatItem {
  id: string
  label: string
  kind: ThemeStatKind
  value?: string
}

export interface ThemePillarItem {
  title: string
  description: string
}

/** Ícones permitidos nas categorias do estilo `guide` da /info. */
export type ThemeInfoGuideIcon = 'compass' | 'sparkles' | 'swords' | 'trophy' | 'coins' | 'shield' | 'book' | 'crown'

export interface ThemeInfoGuideCategory {
  /** Identificador estável; textos em `public:infoGuide.categories.<id>` do locale do tema. */
  id: string
  icon: ThemeInfoGuideIcon
  /** Linhas da categoria; textos em `…categories.<id>.items.<item>`. */
  items: string[]
  /** Hashes antigos (`/info#pvp`) que selecionam esta categoria. */
  aliases?: string[]
}

/** Estilo opcional da /info. Omitido ou `classic` mantém a página padrão. */
export interface ThemeInfoPresentation {
  style: 'classic' | 'guide'
  /** Asset de fundo discreto do cabeçalho (`guide`). */
  heroImage?: string
  categories?: ThemeInfoGuideCategory[]
}

export interface ThemeMemoryScene {
  /** Identificador estável; textos em `public:comingSoonMemories.scenes.<id>`. */
  id: string
  asset: string
  /** `object-position` aplicado à imagem principal e à miniatura. */
  focus?: string
}

/** Estilo opcional da Coming Soon. Omitido ou `classic` mantém a abertura padrão. */
export interface ThemeComingSoonPresentation {
  style: 'classic' | 'memories'
  scenes?: ThemeMemoryScene[]
  /** Fuso IANA usado para exibir data e hora da abertura (ex.: America/Sao_Paulo). */
  timeZone?: string
  /** Asset de fundo fixo: a imagem fica parada e o conteúdo rola por cima. */
  background?: string
  /** `always`: troca as cenas a cada 5 s mesmo com movimento reduzido e sem pausar no ponteiro. */
  autoplay?: 'respect-motion' | 'always'
  /** Asset `.mp3` tocado em loop após o clique no banner da Coming Soon (vale para qualquer estilo). */
  music?: string
  /**
   * `home`: com o Coming Soon ligado, `/` mostra a home clássica com a contagem da abertura
   * entre o slogan e os botões. Omitido ou `page` mantém a página de Coming Soon em `/`.
   */
  placement?: 'page' | 'home'
  /** 0–3 botões no lugar de Entrar/Downloads (`[]` esconde todos); textos em `public:comingSoonActions.<id>`. */
  actions?: ThemeClassicHomeLink[]
  /** Menor unidade do relógio: `days` mostra só dias; padrão `secs`. Vale para as três contagens. */
  precision?: 'days' | 'hours' | 'mins' | 'secs'
  /** Horas (0–72) que a faixa da home mostra "servidor aberto" depois da hora marcada; padrão 0. */
  openBannerHours?: number
}

export interface ThemePresentation {
  renderer: ThemeRendererId
  navigation: ThemeNavigationItem[]
  home: {
    hero: {
      title: string
      description: string
      countdownLabel: string
      countdownAt: string
      actionLabel: string
      actionTo: string
      kicker?: string
      subtitle?: string
      secondaryLabel?: string
      secondaryTo?: string
    }
    features: {
      title: string
      subtitle: string
      actionLabel: string
      actionTo: string
      items: ThemeFeatureItem[]
    }
    ranking: {
      title: string
      subtitle: string
      actionLabel: string
      actionTo: string
      tabs: ThemeRankingTab[]
    }
    cta: { title: string; description: string; actionLabel: string; actionTo: string }
    news: { title: string }
    stats?: { items: ThemeStatItem[] }
    pillars?: { title?: string; items: ThemePillarItem[] }
    /** Ordem e visibilidade das seções da home; omitido = ordem padrão completa. */
    sections?: ThemeHomeSection[]
  }
  footer: { tagline: string; copyright: string }
  shells?: {
    auth: { kicker: string; brand: string }
    panel: { kicker: string; brand: string }
    admin: { kicker: string; brand: string }
  }
}

/** Estilos opcionais por página (`pages` no theme.json), independentes do renderer da home. */
export type ThemeClassicHomeSection = 'features' | 'wiki' | 'clans' | 'rankings' | 'trailer' | 'community'
export type ThemeClassicRankingTab = 'pvp' | 'pk' | 'adena' | 'clans' | 'level' | 'olympiad'

/** Link do tema: rota interna (`/downloads`) ou endereço `https://`. Texto em `public:homeClassic.*.<id>`. */
export interface ThemeClassicHomeLink {
  id: string
  to: string
}

export interface ThemeClassicHomeFeature extends ThemeClassicHomeLink {
  /** Caminho lógico declarado em `assets`. */
  asset: string
}

/** Ajustes da home clássica (sem renderer). Cada campo omitido mantém o padrão do core. */
export interface ThemeClassicHomePresentation {
  hero?: { emblem?: boolean; align?: 'center' | 'start' }
  /** 1–3 botões do topo; textos em `public:homeClassic.actions.<id>`. */
  actions?: ThemeClassicHomeLink[]
  /** 1–3 cards de destaque; textos em `public:homeClassic.features.<id>.title` / `.blurb`. */
  features?: ThemeClassicHomeFeature[]
  /** Ordem e visibilidade das seções abaixo do topo. */
  sections?: ThemeClassicHomeSection[]
  /** Atalhos do ranking exibidos na home, na ordem. */
  rankingTabs?: ThemeClassicRankingTab[]
}

export type ThemeSiteNavItem = 'info' | 'rankings' | 'stores' | 'wiki' | 'news' | 'roadmap' | 'faq'

/** Chrome do site público clássico (menu, aviso e rodapé). Campos omitidos mantêm o padrão. */
export interface ThemeSitePresentation {
  nav?: {
    /** Itens do menu padrão a esconder (Início fica sempre). */
    hide?: ThemeSiteNavItem[]
    /** 0–4 links extras no fim do menu; textos em `public:siteNav.<id>`. */
    extra?: ThemeClassicHomeLink[]
  }
  /** Faixa de aviso no topo do conteúdo; texto em `public:siteNotice.<id>`. */
  notice?: { id: string; to?: string; until?: string }
  footer?: {
    /** Mostra no rodapé as redes cadastradas no painel (Discord, YouTube, Instagram, Facebook, WhatsApp). */
    socials?: boolean
  }
}

export interface ThemePages {
  info?: ThemeInfoPresentation
  comingSoon?: ThemeComingSoonPresentation
  home?: ThemeClassicHomePresentation
  site?: ThemeSitePresentation
}

export interface ThemeSiteMetadata {
  site: {
    name?: string
    slogan?: string
    description?: string
    title?: string
  }
  seo: {
    title?: string
    description?: string
    ogTitle?: string
    ogDescription?: string
    ogImage?: string
  }
  social: {
    discordUrl?: string
    trailerYoutubeId?: string
  }
  server: {
    chronicle?: string
    maxLevel?: number
    rates?: Record<string, string>
    enchant?: Record<string, string>
    features?: string[]
    notes?: Record<string, string>
  }
}

export interface ThemeLayout {
  panel?: {
    sidebarWidth?: number
    density?: 'compact' | 'comfortable' | 'spacious'
    radius?: number
  }
  public?: {
    headerHeight?: number
    containerWidth?: number
  }
  surfaces?: {
    buttonPrimary?: string
    buttonSecondary?: string
    buttonTab?: string
  }
}

export interface ApiTheme {
  id: string
  package_id: string | null
  name: string
  version: string
  author: string
  description: string
  active: boolean
  builtin: boolean
  base_url: string
  stylesheet_url: string | null
  assets: Record<string, string>
  presentation?: ThemePresentation | null
  layout?: ThemeLayout | null
  pages?: ThemePages | null
  metadata?: ThemeSiteMetadata | null
  /** URLs dos overlays i18n (`locales/{pt,en,es}.json`) do pacote ativo. */
  locales?: Partial<Record<'pt' | 'en' | 'es', string>> | null
  /** Layout do catálogo escolhido na staff; vazio usa o renderer do ZIP. */
  selected_template?: string | null
}

export const themeApi = {
  active: () => request<ApiTheme>('/public/theme/'),
  list: () => request<ApiTheme[]>('/staff/themes/'),
  install: (file: File) => {
    const body = new FormData()
    body.append('package', file)
    return request<ApiTheme>('/staff/themes/', { method: 'POST', body })
  },
  activate: (theme: ApiTheme) => request<ApiTheme>(
    theme.builtin ? '/staff/themes/default/activate/' : `/staff/themes/${theme.package_id}/activate/`,
    { method: 'POST', body: '{}' },
  ),
  setTemplate: (theme: ApiTheme, template: string) => request<ApiTheme>(
    theme.builtin ? '/staff/themes/default/template/' : `/staff/themes/${theme.package_id}/template/`,
    { method: 'POST', body: JSON.stringify({ template }) },
  ),
  remove: (theme: ApiTheme) => request<void>(`/staff/themes/${theme.package_id}/`, { method: 'DELETE' }),
}
