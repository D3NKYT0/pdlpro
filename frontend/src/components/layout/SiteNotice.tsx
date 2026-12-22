import { useEffect, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { X } from 'lucide-react'
import type { SiteChrome } from '../../lib/pageStyles'
import { ThemeLink } from '../themes/ThemeLink'
import './site-chrome.css'

const DISMISSED_KEY = 'pdl.siteNotice.dismissed'

function readDismissed() {
  try {
    return window.localStorage.getItem(DISMISSED_KEY)
  } catch {
    return null
  }
}

/**
 * Faixa de aviso declarada em `pages.site.notice`. Some depois de `until`, quando o
 * locale não traz texto ou quando o visitante fecha (lembrado por `id` no navegador).
 */
export function SiteNotice({ notice }: { notice: SiteChrome['notice'] }) {
  const { t } = useTranslation('public')
  const [dismissed, setDismissed] = useState(readDismissed)
  const [now, setNow] = useState(() => Date.now())
  const until = notice?.until ?? null

  useEffect(() => {
    if (until === null) return undefined
    const remaining = until - Date.now()
    if (remaining <= 0) return undefined
    const timer = window.setTimeout(() => setNow(Date.now()), Math.min(remaining, 2 ** 31 - 1))
    return () => window.clearTimeout(timer)
  }, [until])

  if (!notice || dismissed === notice.id || (until !== null && now >= until)) return null
  const text = t(`siteNotice.${notice.id}`, { defaultValue: '' })
  if (!text) return null

  const dismiss = () => {
    try {
      window.localStorage.setItem(DISMISSED_KEY, notice.id)
    } catch {
      /* navegação privada: fecha só nesta visita */
    }
    setDismissed(notice.id)
  }

  return (
    <aside className="site-notice" data-theme-part="site-notice" aria-label={t('siteNotice.label')}>
      <p>{notice.to ? <ThemeLink link={{ to: notice.to }}>{text}</ThemeLink> : text}</p>
      <button type="button" className="site-notice__close" aria-label={t('siteNotice.dismiss')} onClick={dismiss}>
        <X aria-hidden="true" size={16} />
      </button>
    </aside>
  )
}
