import { useLocalizedPresentation } from '../theme/useLocalizedPresentation'
import { useResourceControls } from '../contexts/ResourceControlsContext'
import { MicroResource } from '../components/programs/MicroResource'
import { useQuery } from '@tanstack/react-query'
import { Fragment, useState, type CSSProperties, type ReactNode } from 'react'
import { Link } from 'react-router-dom'
import { Trans, useTranslation } from 'react-i18next'
import { resolveHomeIdentity } from '../lib/site-metadata'
import { contentApi, programsApi, serverApi } from '../services/api'
import { contentLang } from '../i18n/locale'
import { themeAsset, themeImage } from '../theme/assets'
import { useTheme } from '../theme/ThemeProvider'
import { PortalHomePage } from '../components/themes/PortalTheme'
import { ClubHomePage } from '../components/themes/ClubTheme'
import { CatalogHomePage, isGemwright, isVesperlyn, resolveTemplateId } from '../theme/templates'
import { PdlHeroEmblem } from '../components/PdlSymbol'
import { ThemeHeroVideo } from '../components/ThemeHeroVideo'
import { HomeOpeningCountdown } from '../components/comingSoon/HomeOpeningCountdown'
import { classicHomeStyle, isExternalThemeLink, launchCountdownOnHome } from '../lib/pageStyles'
import type { ThemeClassicHomeLink, ThemeClassicHomeSection } from '../services/api'
import { PublicSupporters } from '../components/programs/PublicSupporters'
import './home-classic.css'

/** Posições pedidas à API (o máximo público): a contagem da home só é exata abaixo disso. */
const CLAN_COUNT_LIMIT = 50

function clanInitial(name: string) {
  return (name.trim()[0] || '?').toUpperCase()
}

function sectionArt(image: string) {
  return { '--section-art': `url(${themeImage(image)})` } as CSSProperties
}

/** Link declarado pelo tema: `https://` abre em nova aba; o resto navega no SPA. */
function ThemeLink({ link, children, className }: { link: Pick<ThemeClassicHomeLink, 'to'>; children: ReactNode; className?: string }) {
  if (isExternalThemeLink(link.to)) {
    return <a className={className} href={link.to} target="_blank" rel="noreferrer">{children}</a>
  }
  return <Link className={className} to={link.to}>{children}</Link>
}

function DefaultHomePage() {
  const { t, i18n } = useTranslation('public')
  const theme = useTheme()
  const homeStyle = classicHomeStyle(theme)
  const language = contentLang(i18n.language)
  const resources = useQuery({ queryKey: ['resources'], queryFn: programsApi.resources, staleTime: 15000 })
  const isWikiEnabled = !resources.data?.some((r) => r.code === 'wiki' && !r.enabled)
  const isNewsEnabled = !resources.data?.some((r) => r.code === 'news' && !r.enabled)
  const displayOn = useResourceControls()
  const status = useQuery({ queryKey: ['server-status'], queryFn: serverApi.status, enabled: displayOn('server-status') || displayOn('players-online') })
  const info = useQuery({ queryKey: ['server-info'], queryFn: serverApi.info })
  const news = useQuery({
    queryKey: ['news', language],
    queryFn: () => contentApi.news(language),
    enabled: Boolean(resources.data) && isNewsEnabled,
  })
  const wiki = useQuery({
    queryKey: ['wiki', language],
    queryFn: () => contentApi.wiki(undefined, language),
    enabled: Boolean(resources.data) && isWikiEnabled,
  })
  const clansOn = displayOn('rankings-clans')
  const clans = useQuery({
    queryKey: ['rankings', 'clans', CLAN_COUNT_LIMIT],
    queryFn: () => serverApi.rankings('clans', CLAN_COUNT_LIMIT),
    enabled: clansOn,
  })
  const clanCount = clans.isError || !clans.data
    ? '—'
    : clans.data.length >= CLAN_COUNT_LIMIT ? `${CLAN_COUNT_LIMIT}+` : String(clans.data.length)
  const discord = info.data?.discord_url || (import.meta.env.VITE_DISCORD_URL as string | undefined)
  const trailerId = info.data?.trailer_youtube_id || (import.meta.env.VITE_TRAILER_YOUTUBE_ID as string | undefined) || 'Mm19W1PKMFQ'
  const [trailerPlaying, setTrailerPlaying] = useState(false)
  const numberLocale = i18n.language === 'en' ? 'en-US' : i18n.language === 'es' ? 'es-ES' : 'pt-BR'
  const formatScore = (value: number) => value.toLocaleString(numberLocale)

  const wikiLinks = [
    { to: '/info#rates', label: t('home.wikiRates') },
    { to: '/info#enchant', label: t('home.wikiEnchant') },
    { to: '/info#pvp', label: t('home.wikiSiege') },
    { to: '/info#comecar', label: t('home.wikiStart') },
    { to: '/faq', label: t('home.wikiFaq') },
  ]

  const chronicleCards = [
    {
      to: '/news',
      image: 'home/archive-v2.webp',
      kicker: t('home.chronicleKicker'),
      title: t('home.chronicleNews'),
    },
    {
      to: '/roadmap',
      image: 'home/cinematic-v2.webp',
      kicker: t('home.seasonKicker'),
      title: t('home.seasonRoadmap'),
    },
  ]

  const rankingCatalog = {
    pvp: { label: t('home.rankTabPvp'), icon: 'fa-khanda' },
    pk: { label: t('home.rankTabPk'), icon: 'fa-skull' },
    adena: { label: t('home.rankTabAdena'), icon: 'fa-coins' },
    clans: { label: t('home.rankTabClans'), icon: 'fa-shield-halved' },
    level: { label: t('home.rankTabLevel'), icon: 'fa-star' },
    olympiad: { label: t('home.rankTabOlympiad'), icon: 'fa-trophy' },
  }
  const rankingLinks = homeStyle.rankingTabs
    .filter((tab) => displayOn(`rankings-${tab}`))
    .map((tab) => ({ to: `/rankings?tab=${tab}`, ...rankingCatalog[tab] }))

  const defaultFeatures = [
    {
      to: '/info#rates',
      image: 'home/chronicle-rates-v2.webp',
      title: t('home.featureRatesTitle'),
      blurb: t('home.featureRatesBlurb'),
    },
    {
      to: '/info#pvp',
      image: 'home/castle-siege-v2.webp',
      title: t('home.featureSiegeTitle'),
      blurb: t('home.featureSiegeBlurb'),
    },
    {
      to: '/rankings',
      image: 'home/hall-of-fame-v2.webp',
      title: t('home.featureFameTitle'),
      blurb: t('home.featureFameBlurb'),
    },
  ]
  const features = homeStyle.features
    ? homeStyle.features.map((item) => ({
        to: item.to,
        src: themeAsset(item.asset),
        title: t(`homeClassic.features.${item.id}.title`, { defaultValue: item.id }),
        blurb: t(`homeClassic.features.${item.id}.blurb`, { defaultValue: '' }),
      }))
    : defaultFeatures.map(({ image, ...item }) => ({ ...item, src: themeImage(image) }))

  const envName = (import.meta.env.VITE_SERVER_NAME as string | undefined)?.trim() || ''
  const envDescription = (import.meta.env.VITE_SERVER_DESCRIPTION as string | undefined)?.trim() || ''
  const { name: serverName, description: serverDescription } = resolveHomeIdentity(
    info.data,
    theme,
    envName,
    envDescription,
    t('home.defaultTitle'),
    t('home.defaultDescription'),
  )
  const wikiItems = wiki.data?.length
    ? wiki.data.slice(0, 5).map((page) => ({ to: `/wiki/${page.slug}`, label: page.title }))
    : wikiLinks
  const updateCards = (news.data ?? []).length
    ? (news.data ?? []).slice(0, 2).map((item, index) => ({
        to: `/news/${item.slug}`,
        image: chronicleCards[index % chronicleCards.length].image,
        kicker: t('home.updateKicker'),
        title: item.title,
      }))
    : chronicleCards

  const sectionViews: Record<ThemeClassicHomeSection, ReactNode> = {
    features: (
      <section className="f home-features" id="features">
        <div className="f-title title container">
          <span>
            <img src={themeImage('icons/text.png')} alt="" />
            {t('home.featuresKicker')}
          </span>
          <h1>{t('home.featuresTitle')}</h1>
        </div>
        {theme.id !== 'saga' ? (
          <div className="character" aria-hidden="true">
            <img src={themeImage('home/aden-guardian-v2.webp')} alt="" />
          </div>
        ) : null}
        <div className="f-list container">
          {features.map((item, index) => (
            <ThemeLink className={`f${index + 1}`} key={`${index}-${item.to}`} link={item}>
              <div style={{ background: `url(${item.src}) center / cover no-repeat` }}>
                <span>
                  <p>{item.title}</p>
                  <em>{item.blurb}</em>
                  <img src={themeImage('features/icon.png')} alt="" />
                </span>
              </div>
            </ThemeLink>
          ))}
        </div>
      </section>
    ),
    wiki: isWikiEnabled ? (
        <section className="w home-wiki" style={sectionArt('home/archive-v2.webp')}>
          <div className="w-title title container">
            <span>
              <img src={themeImage('icons/text.png')} alt="" />
              {t('home.wikiKicker')}
            </span>
            <h1>{t('home.wikiTitle')}</h1>
          </div>
          <div className="w-list container">
            <span className="line">
              <img src={themeImage('icons/line.png')} alt="" />
            </span>
            <div className="wiki">
              <div>
                <span>
                  {t('home.wikiGuides')}
                  <Link to="/wiki" aria-label={t('home.wikiOpen')}>
                    <img src={themeImage('icons/more.png')} alt="" />
                  </Link>
                </span>
                <ul>
                  {wikiItems.map((item) => (
                    <li key={`${item.to}-${item.label}`}>
                      <Link to={item.to}>
                        <span />
                        {item.label}
                      </Link>
                    </li>
                  ))}
                </ul>
              </div>
            </div>
            {updateCards.map((item) => (
              <Link key={`${item.to}-${item.title}`} to={item.to} className="update">
                <div style={{ background: `url(${themeImage(item.image)}) center / cover no-repeat` }}>
                  <div>
                    <span>{item.kicker}</span>
                    <p>{item.title}</p>
                  </div>
                </div>
              </Link>
            ))}
          </div>
        </section>
      ) : null,
    clans: clansOn ? (
      <section className="home-clans" id="top-clans" style={sectionArt('home/clans-v2.webp')}>
        <div className="title container">
          <span>
            <img src={themeImage('icons/text.png')} alt="" />
            {t('home.clansKicker')}
          </span>
          <h1>{t('home.clansTitle')}</h1>
        </div>

        {clans.isLoading ? (
          <div className="home-empty container">
            <span className="home-crest" aria-hidden="true">
              <i className="fa-solid fa-shield-halved" />
            </span>
            <p>{t('home.clansLoading')}</p>
          </div>
        ) : clans.data?.length ? (
          <>
            <div className="clan-podium container">
              {clans.data.slice(0, 3).map((clan, index) => (
                <article className={`clan-card place-${index + 1}`} key={`${clan.position}-${clan.name}`}>
                  <div className="clan-card-inner">
                    <span className="clan-place">
                      {index === 0 ? <i className="fa-solid fa-crown" /> : null}
                      {t('home.clansPlace', { n: clan.position })}
                    </span>
                    <span className="home-crest" aria-hidden="true">
                      <span>{clanInitial(clan.name)}</span>
                    </span>
                    <h3>{clan.name}</h3>
                    <strong>{formatScore(clan.value)}</strong>
                    <em>{t('home.clansReputation')}</em>
                  </div>
                </article>
              ))}
            </div>
            {clans.data.length > 3 ? (
              <ol className="clan-board container">
                {clans.data.slice(3, 8).map((clan) => (
                  <li key={`${clan.position}-${clan.name}`}>
                    <span className="clan-board-rank">{clan.position}</span>
                    <span className="home-crest sm" aria-hidden="true">
                      <span>{clanInitial(clan.name)}</span>
                    </span>
                    <span className="clan-board-name">{clan.name}</span>
                    <span className="clan-board-score">{formatScore(clan.value)}</span>
                  </li>
                ))}
              </ol>
            ) : null}
            <div className="home-more container">
              <Link to="/rankings?tab=clans">
                {t('home.clansFullRanking')}
                <img src={themeImage('icons/more.png')} alt="" />
              </Link>
            </div>
          </>
        ) : (
          <div className="home-empty container">
            <span className="home-crest" aria-hidden="true">
              <i className="fa-solid fa-shield-halved" />
            </span>
            <p>{t('home.clansEmpty')}</p>
            <Link to="/rankings?tab=clans">{t('home.clansSeeRankings')}</Link>
          </div>
        )}
      </section>
    ) : null,
    rankings: (
      <section className="home-rankings" style={sectionArt('home/rankings-v2.webp')}>
        <div className="title container">
          <span>
            <img src={themeImage('icons/text.png')} alt="" />
            {t('home.rankingsKicker')}
          </span>
          <h1>{t('home.rankingsTitle')}</h1>
        </div>

        <div className="ranking-tiles container">
          {rankingLinks.map((item) => (
            <Link className="ranking-tile" key={item.to} to={item.to}>
              <span className="ranking-tile-inner">
                <i className={`fa-solid ${item.icon}`} />
                <strong>{item.label}</strong>
              </span>
            </Link>
          ))}
        </div>

        <div className="server-plaque container">
          <MicroResource code="players-online"><div>
            <strong>{status.data?.players_online ?? 0}</strong>
            <span>{t('home.statOnline')}</span>
          </div></MicroResource>
          {clansOn ? (
            <div>
              <strong>{clanCount}</strong>
              <span>{t('home.statClans')}</span>
            </div>
          ) : null}
          <div>
            <strong>24/7</strong>
            <span>{t('home.statUptime')}</span>
          </div>
          <MicroResource code="server-status"><div>
            <strong className={status.data?.game_online ? 'is-online' : 'is-offline'}>
              <i className="fas fa-circle" />
              {status.data?.game_online ? t('home.statOnline') : t('home.statOffline')}
            </strong>
            <span>{t('home.statServer')}</span>
          </div></MicroResource>
        </div>

        <div className="home-cta container">
          <span>
            <img src={themeImage('icons/text.png')} alt="" />
            {t('home.ctaKicker')}
          </span>
          <p>{t('home.ctaBlurb')}</p>
          <div className="home-cta-links">
            <Link to="/downloads">{t('home.downloadShort')}</Link>
            <Link to="/register">{t('home.createAccount')}</Link>
          </div>
        </div>
      </section>
    ),
    trailer: (
      <section className="trailer-section" style={sectionArt(theme.id === 'saga' ? 'home/cinematic-clean.jpg' : 'home/cinematic-v2.webp')}>
        <div className="title container">
          <span>
            <img src={themeImage('icons/text.png')} alt="" />
            {t('home.trailerKicker')}
          </span>
          <h1>{t('home.trailerTitle')}</h1>
        </div>
        <div className="trailer-frame container">
          <div className="trailer-frame-inner">
            {trailerPlaying ? (
              <iframe
                src={`https://www.youtube-nocookie.com/embed/${trailerId}?autoplay=1`}
                title={t('home.trailerIframe')}
                allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture"
                allowFullScreen
                referrerPolicy="strict-origin-when-cross-origin"
              />
            ) : (
              <button
                type="button"
                className="trailer-facade"
                onClick={() => setTrailerPlaying(true)}
                aria-label={t('home.trailerPlay')}
              >
                <img
                  src={`https://i.ytimg.com/vi/${trailerId}/hqdefault.jpg`}
                  alt=""
                  loading="lazy"
                  decoding="async"
                />
                <span className="trailer-facade-play" aria-hidden="true" />
              </button>
            )}
          </div>
        </div>
        <p className="trailer-description">{t('home.trailerBlurb')}</p>
      </section>
    ),
    community: discord ? (
        <section className="c">
          <div className="c-title title container">
            <span>
              <img src={themeImage('icons/text.png')} alt="" />
              {t('home.communityKicker')}
            </span>
            <h1>
              <Trans i18nKey="home.communityTitle" ns="public" components={{ strong: <strong /> }} />
            </h1>
          </div>
          <div className="c-link">
            <a href={discord} target="_blank" rel="noreferrer">
              <i className="fa-brands fa-discord" />
            </a>
          </div>
        </section>
      ) : null,
  }
  return (
    <div data-theme-part="home">
      <section className="h" data-hero-align={homeStyle.align}>
        <ThemeHeroVideo />
        {homeStyle.emblem ? <div className="h-logo"><PdlHeroEmblem /></div> : null}
        <h1>{serverName}</h1>
        <p className="hero-description">"{serverDescription}"</p>
        {launchCountdownOnHome(theme) && info.data?.coming_soon && info.data.coming_soon_at && (
          <HomeOpeningCountdown target={info.data.coming_soon_at} timeZone={theme.pages?.comingSoon?.timeZone} />
        )}
        <div className="h-link">
          {homeStyle.actions ? homeStyle.actions.map((action) => (
            <ThemeLink key={action.id} link={action}>
              {t(`homeClassic.actions.${action.id}`, { defaultValue: action.id })}
            </ThemeLink>
          )) : (
            <>
              <Link to="/downloads">{t('home.downloadGame')}</Link>
              <Link to="/register">{t('home.createMaster')}</Link>
            </>
          )}
        </div>
        {homeStyle.sections.includes('features') ? (
          <div className="h-scroll">
            <a href="#features">
              <img src={themeImage('icons/scroll.png')} alt="" />
            </a>
          </div>
        ) : null}
      </section>

      {homeStyle.sections.map((id) => <Fragment key={id}>{sectionViews[id]}</Fragment>)}
    </div>
  )
}

function HomeContent() {
  const theme = useTheme()
  const presentation = useLocalizedPresentation(theme.presentation)
  const templateId = resolveTemplateId(presentation?.renderer)
  if (isVesperlyn(presentation?.renderer) && presentation) {
    return <ClubHomePage presentation={presentation} />
  }
  if (isGemwright(presentation?.renderer) && presentation) {
    return <PortalHomePage presentation={presentation} />
  }
  if (templateId && presentation) {
    return <CatalogHomePage presentation={presentation} templateId={templateId} />
  }
  return <DefaultHomePage />
}

export function HomePage() {
  return <><HomeContent /><PublicSupporters /></>
}
