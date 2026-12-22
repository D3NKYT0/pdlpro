import { useEffect, useState } from 'react'
import { Link, useLocation } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { useTranslation } from 'react-i18next'
import { CircleUserRound } from 'lucide-react'
import { useAuth } from '../../contexts/AuthContext'
import { LANDING_PATHS, useLandingPath } from '../../hooks/useLandingPath'
import { resolveSiteBrand } from '../../lib/site-brand'
import { programsApi, serverApi } from '../../services/api'
import { LanguageSwitcher } from '../i18n/LanguageSwitcher'
import { PdlSymbol } from '../PdlSymbol'
import { extensionNavItems, isExtensionResourceEnabled } from '../../extensions'
import { isExternalThemeLink, siteChrome } from '../../lib/pageStyles'
import type { ThemeSiteNavItem } from '../../services/api'
import { useTheme } from '../../theme/ThemeProvider'

function navActive(path: string, to: string, end?: boolean) {
  if (end) {
    // Landing cancela em `/` (site aberto) ou fica em `/home` (Coming Soon / pós-login).
    if (LANDING_PATHS.includes(to)) return LANDING_PATHS.includes(path)
    return path === to
  }
  return path === to || path.startsWith(`${to}/`)
}

export function SiteNav() {
  const { t } = useTranslation('public')
  const { user } = useAuth()
  const { pathname } = useLocation()
  const landingPath = useLandingPath()
  const [menuOpen, setMenuOpen] = useState(false)
  const [scrolled, setScrolled] = useState(false)
  const resources = useQuery({
    queryKey: ['resources'],
    queryFn: programsApi.resources,
    staleTime: 15000,
  })
  const info = useQuery({ queryKey: ['server-info'], queryFn: serverApi.info })
  const brand = resolveSiteBrand(info.data)
  const chrome = siteChrome(useTheme())
  type NavLink = { to: string; label: string; end?: boolean; resource?: string; id?: ThemeSiteNavItem }
  const links = ([
    { to: landingPath, label: t('nav.home'), end: true },
    { to: '/info', label: t('nav.info'), id: 'info' },
    { to: '/rankings', label: t('nav.rankings'), resource: 'rankings', id: 'rankings' },
    { to: '/stores', label: t('nav.stores'), resource: 'game-stores', id: 'stores' },
    { to: '/wiki', label: t('nav.wiki'), resource: 'wiki', id: 'wiki' },
    { to: '/news', label: t('nav.news'), resource: 'news', id: 'news' },
    { to: '/roadmap', label: t('nav.roadmap'), resource: 'roadmap', id: 'roadmap' },
    { to: '/faq', label: t('nav.faq'), resource: 'faq', id: 'faq' },
  ] satisfies NavLink[] as NavLink[]).filter((link) => !link.id || !chrome.hiddenNav.has(link.id))
  const downloadsEnabled = !resources.data?.some((r) => r.code === 'downloads' && !r.enabled)
  const extensionLinks: Array<{ to: string; label: string; end?: boolean }> = extensionNavItems('public')
    .filter((item) => isExtensionResourceEnabled(resources.data, item.resource))
    .map((item) => ({
      to: item.to,
      label: t(item.labelKey, { ns: item.ns }),
    }))
  const visibleLinks: Array<{ to: string; label: string; end?: boolean }> = [
    ...links.filter(
      (link) => !link.resource || !resources.data?.some((r) => r.code === link.resource && !r.enabled),
    ),
    ...extensionLinks,
    ...chrome.extraNav.map((item) => ({ to: item.to, label: t(`siteNav.${item.id}`, { defaultValue: item.id }) })),
  ]

  useEffect(() => {
    const onScroll = () => setScrolled(window.scrollY > 1)
    onScroll()
    window.addEventListener('scroll', onScroll, { passive: true })
    return () => window.removeEventListener('scroll', onScroll)
  }, [])

  useEffect(() => {
    setMenuOpen(false)
  }, [pathname])

  useEffect(() => {
    if (!menuOpen) return
    const closeOnEscape = (event: KeyboardEvent) => {
      if (event.key === 'Escape') setMenuOpen(false)
    }
    document.addEventListener('keydown', closeOnEscape)
    return () => document.removeEventListener('keydown', closeOnEscape)
  }, [menuOpen])

  return (
    <nav className={`site-nav${scrolled ? ' scrolled' : ''}`} aria-label={t('nav.main')}>
      <div className="site-nav-shell">
        <Link className="site-nav-brand" to={landingPath} aria-label={t('nav.brandHome', { name: brand.name })}>
          <PdlSymbol className="site-brand-mark" />
          <span className="site-brand-copy"><strong>{brand.name}</strong><small>{brand.tagline}</small></span>
        </Link>

        <button type="button" className="open" aria-label={t('nav.openMenu')} aria-expanded={menuOpen} aria-controls="site-navigation-drawer" onClick={() => setMenuOpen(true)}>
          <i className="fa-solid fa-bars" aria-hidden="true" />
        </button>

        <div className={`site-nav-drawer${menuOpen ? ' is-open' : ''}`} id="site-navigation-drawer">
          <div className="site-nav-drawer-head">
            <PdlSymbol className="site-brand-mark" />
            <span>{t('nav.exploreRealm')}</span>
            <button type="button" className="close" aria-label={t('nav.closeMenu')} onClick={() => setMenuOpen(false)}>
              <i className="fa-solid fa-xmark" aria-hidden="true" />
            </button>
          </div>
          <ul>
            {visibleLinks.map((link) => {
              const active = navActive(pathname, link.to, link.end)
              return (
                <li key={link.to} className={active ? 'active' : undefined}>
                  {isExternalThemeLink(link.to)
                    ? <a href={link.to} target="_blank" rel="noreferrer">{link.label}</a>
                    : <Link to={link.to} aria-current={active ? 'page' : undefined}>{link.label}</Link>}
                </li>
              )
            })}
          </ul>
        </div>

        <div className="site-nav-actions">
          <LanguageSwitcher className="language-switcher site-nav-language" id="nav-language" />
          {user ? (
            <Link className="user" to="/panel">
              <CircleUserRound aria-hidden="true" />
              <span>{t('nav.myAccount')}</span>
            </Link>
          ) : (
            <Link className="user" to="/login">
              <CircleUserRound aria-hidden="true" />
              <span>{t('nav.signIn')}</span>
            </Link>
          )}
          {downloadsEnabled ? <Link className="download" to="/downloads">{t('nav.download')}</Link> : null}
        </div>
      </div>
      <button className={`site-nav-backdrop${menuOpen ? ' is-open' : ''}`} type="button" aria-hidden="true" tabIndex={-1} onClick={() => setMenuOpen(false)} />
    </nav>
  )
}
