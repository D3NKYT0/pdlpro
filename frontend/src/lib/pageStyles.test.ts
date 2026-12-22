import { describe, expect, it } from 'vitest'
import type { ApiTheme } from '../services/api'
import { classicHomeStyle, comingSoonMemoriesStyle, comingSoonOptions, siteChrome, comingSoonMusic, guideRates, infoGuideStyle, isExternalThemeLink, launchCountdownOnHome, resolveInfoGuideHash } from './pageStyles'

const categories = [
  { id: 'general', icon: 'compass' as const, items: ['fairPlay'], aliases: ['geral'] },
  { id: 'combat', icon: 'swords' as const, items: ['pvpZones'], aliases: ['pvp'] },
  { id: 'enchant', icon: 'shield' as const, items: ['safe'] },
]

function theme(pages: unknown) {
  return { pages } as Pick<ApiTheme, 'pages'>
}

describe('infoGuideStyle', () => {
  it('só ativa o guia quando o tema declara style guide com categorias', () => {
    expect(infoGuideStyle(null)).toBeNull()
    expect(infoGuideStyle(theme(null))).toBeNull()
    expect(infoGuideStyle(theme({ info: { style: 'classic', categories } }))).toBeNull()
    expect(infoGuideStyle(theme({ info: { style: 'guide', categories: [] } }))).toBeNull()
    expect(infoGuideStyle(theme({ info: { style: 'guide', categories, heroImage: 'images/info/hero.webp' } }))).toEqual({
      categories,
      heroImage: 'images/info/hero.webp',
    })
  })

  it('ignora categorias sem linhas', () => {
    const style = infoGuideStyle(theme({ info: { style: 'guide', categories: [...categories, { id: 'empty', icon: 'book', items: [] }] } }))
    expect(style?.categories.map((item) => item.id)).toEqual(['general', 'combat', 'enchant'])
    expect(style?.heroImage).toBeNull()
  })
})

describe('comingSoonMemoriesStyle', () => {
  it('só ativa memories com cenas válidas', () => {
    expect(comingSoonMemoriesStyle(theme({ comingSoon: { style: 'classic' } }))).toBeNull()
    expect(comingSoonMemoriesStyle(theme({ comingSoon: { style: 'memories', scenes: [] } }))).toBeNull()
    expect(
      comingSoonMemoriesStyle(theme({ comingSoon: { style: 'memories', timeZone: 'America/Sao_Paulo', scenes: [{ id: 'a', asset: 'images/a.webp' }, { id: 'b', asset: '' }] } })),
    ).toEqual({ scenes: [{ id: 'a', asset: 'images/a.webp' }], timeZone: 'America/Sao_Paulo', background: null, autoplay: 'respect-motion' })
  })
})

describe('resolveInfoGuideHash', () => {
  it('mantém os links antigos da /info', () => {
    expect(resolveInfoGuideHash('', categories)).toEqual({ category: null, anchor: null })
    expect(resolveInfoGuideHash('#geral', categories)).toEqual({ category: 'general', anchor: 'guide-content' })
    expect(resolveInfoGuideHash('#pvp', categories)).toEqual({ category: 'combat', anchor: 'guide-content' })
    expect(resolveInfoGuideHash('#enchant', categories)).toEqual({ category: 'enchant', anchor: 'guide-content' })
    expect(resolveInfoGuideHash('#features', categories)).toEqual({ category: 'general', anchor: 'features' })
    expect(resolveInfoGuideHash('#rates', categories)).toEqual({ category: null, anchor: 'rates' })
    expect(resolveInfoGuideHash('#comecar', categories)).toEqual({ category: null, anchor: 'comecar' })
  })

  it('ignora hashes desconhecidos ou malformados sem quebrar', () => {
    expect(resolveInfoGuideHash('#nada', categories)).toEqual({ category: null, anchor: null })
    expect(resolveInfoGuideHash('#%E0%A4%A', categories)).toEqual({ category: null, anchor: null })
  })
})

describe('guideRates', () => {
  it('junta EXP e SP quando iguais e omite valores vazios', () => {
    expect(guideRates({ xp: 'x20', sp: 'x20', adena: 'x5', drop: 'x1', spoil: 'x1' })).toEqual([
      { id: 'xpSp', value: 'x20' },
      { id: 'adena', value: 'x5' },
      { id: 'drop', value: 'x1' },
      { id: 'spoil', value: 'x1' },
    ])
  })

  it('separa EXP e SP quando diferentes', () => {
    expect(guideRates({ xp: 'x20', sp: 'x10', drop: '' })).toEqual([
      { id: 'xp', value: 'x20' },
      { id: 'sp', value: 'x10' },
    ])
    expect(guideRates(undefined)).toEqual([])
  })
})

describe('comingSoonMusic', () => {
  it('lê a trilha em qualquer estilo da Coming Soon', () => {
    expect(comingSoonMusic(theme(null))).toBeNull()
    expect(comingSoonMusic(theme({ comingSoon: { style: 'classic', music: 'audio/dion.mp3' } }))).toBe('audio/dion.mp3')
    expect(comingSoonMusic(theme({ comingSoon: { style: 'memories', scenes: [] } }))).toBeNull()
  })
})

describe('launchCountdownOnHome', () => {
  const home = { comingSoon: { style: 'classic', placement: 'home' } } as ApiTheme['pages']
  it('liga só com placement home na home clássica', () => {
    expect(launchCountdownOnHome({ pages: home, presentation: null, selected_template: null } as never)).toBe(true)
    expect(launchCountdownOnHome({ pages: { comingSoon: { style: 'classic', placement: 'page' } }, presentation: null } as never)).toBe(false)
    expect(launchCountdownOnHome({ pages: null, presentation: null } as never)).toBe(false)
    expect(launchCountdownOnHome(null)).toBe(false)
  })
  it('não liga com renderer ou template de catálogo, onde a faixa não existe', () => {
    expect(launchCountdownOnHome({ pages: home, presentation: { renderer: 'vesperlyn' } } as never)).toBe(false)
    expect(launchCountdownOnHome({ pages: home, presentation: null, selected_template: 'warhorn' } as never)).toBe(false)
  })
})

describe('classicHomeStyle', () => {
  it('sem pages.home mantém o padrão do core', () => {
    expect(classicHomeStyle(null)).toEqual({
      emblem: true, align: 'center', actions: null, features: null,
      sections: ['features', 'wiki', 'clans', 'rankings', 'trailer', 'community'],
      rankingTabs: ['pvp', 'pk', 'adena', 'clans', 'level', 'olympiad'],
    })
  })
  it('descarta valores desconhecidos, repetidos e excedentes', () => {
    const style = classicHomeStyle({ pages: { home: {
      hero: { emblem: false, align: 'start' },
      actions: [1, 2, 3, 4].map((n) => ({ id: `a${n}`, to: '/x' })),
      features: [{ id: 'f', to: '/x', asset: '' }],
      sections: ['shop', 'trailer', 'trailer'],
      rankingTabs: ['karma'],
    } } } as never)
    expect(style.emblem).toBe(false)
    expect(style.align).toBe('start')
    expect(style.actions).toHaveLength(3)
    expect(style.features).toBeNull()
    expect(style.sections).toEqual(['trailer'])
    expect(style.rankingTabs).toHaveLength(6)
  })
  it('isExternalThemeLink só reconhece https', () => {
    expect(isExternalThemeLink('https://discord.gg/x')).toBe(true)
    expect(isExternalThemeLink('/downloads')).toBe(false)
    expect(isExternalThemeLink('http://x.dev')).toBe(false)
  })
})

describe('comingSoonOptions', () => {
  it('padrão: botões do core, segundos e sem aviso', () => {
    expect(comingSoonOptions(null)).toEqual({ actions: null, precision: 'secs', openBannerHours: 0 })
  })
  it('respeita lista vazia, limita botões e horas e ignora precisão desconhecida', () => {
    const options = comingSoonOptions({ pages: { comingSoon: {
      style: 'classic', actions: [], precision: 'weeks', openBannerHours: 500,
    } } } as never)
    expect(options).toEqual({ actions: [], precision: 'secs', openBannerHours: 72 })
    expect(comingSoonOptions({ pages: { comingSoon: { style: 'classic', precision: 'mins', openBannerHours: 5,
      actions: [1, 2, 3, 4].map((n) => ({ id: `a${n}`, to: '/x' })) } } } as never))
      .toMatchObject({ precision: 'mins', openBannerHours: 5, actions: [{ id: 'a1' }, { id: 'a2' }, { id: 'a3' }] })
  })
})

describe('siteChrome', () => {
  it('padrão: menu completo, sem aviso e sem redes no rodapé', () => {
    const chrome = siteChrome(null)
    expect([...chrome.hiddenNav]).toEqual([])
    expect(chrome).toMatchObject({ extraNav: [], notice: null, footerSocials: false })
  })
  it('lê pages.site e limita os links extras', () => {
    const chrome = siteChrome({ pages: { site: {
      nav: { hide: ['faq'], extra: [1, 2, 3, 4, 5].map((n) => ({ id: `l${n}`, to: '/x' })) },
      notice: { id: 'launch', until: '2027-03-06T21:00:00Z' },
      footer: { socials: true },
    } } } as never)
    expect(chrome.hiddenNav.has('faq')).toBe(true)
    expect(chrome.extraNav).toHaveLength(4)
    expect(chrome.notice).toEqual({ id: 'launch', to: null, until: Date.parse('2027-03-06T21:00:00Z') })
    expect(chrome.footerSocials).toBe(true)
  })
})
