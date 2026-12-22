import { useEffect, useMemo, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { formatLaunchDate } from '../../lib/formatters'
import { type CountdownUnit, useLaunchCountdown, visibleUnits } from './launch'
import './home-opening-countdown.css'

const labels = {
  days: 'comingSoon.unitDays', hours: 'comingSoon.unitHours',
  mins: 'comingSoon.unitMins', secs: 'comingSoon.unitSecs',
} as const

const HOUR = 3_600_000

/** Re-renderiza quando o aviso pós-abertura vence; `false` quando já venceu ou não existe. */
function useOpenNotice(target: string, finished: boolean, hours: number) {
  const until = Date.parse(target) + hours * HOUR
  const [now, setNow] = useState(() => Date.now())
  const active = finished && hours > 0 && Number.isFinite(until) && now < until
  useEffect(() => {
    if (!finished) return undefined
    setNow(Date.now())
    const remaining = until - Date.now()
    if (!(remaining > 0)) return undefined
    const timer = window.setTimeout(() => setNow(Date.now()), Math.min(remaining, 2 ** 31 - 1))
    return () => window.clearTimeout(timer)
  }, [finished, until])
  return active
}

export function HomeOpeningCountdown({ target, timeZone, precision = 'secs', openBannerHours = 0 }: {
  target: string
  timeZone?: string | null
  /** Menor unidade exibida (`pages.comingSoon.precision`). */
  precision?: CountdownUnit
  /** Horas mostrando "servidor aberto" depois da hora marcada (`pages.comingSoon.openBannerHours`). */
  openBannerHours?: number
}) {
  const { t, i18n } = useTranslation('public')
  const date = useMemo(() => formatLaunchDate(target, timeZone, 'long'), [target, timeZone, i18n.language])
  const countdown = useLaunchCountdown(date ? target : null)
  const openNotice = useOpenNotice(target, Boolean(date) && countdown.finished, openBannerHours)
  if (!date) return null
  if (countdown.finished) {
    return openNotice ? (
      <div className="home-opening is-open" role="status">
        <div className="home-opening__date">
          <span>{t('home.grandOpening')}</span>
          <strong>{t('home.serverOpen')}</strong>
        </div>
      </div>
    ) : null
  }
  return (
    <div className="home-opening">
      <div className="home-opening__date">
        <span>{t('home.grandOpening')}</span>
        <time dateTime={target}>
          <strong>{date.date}</strong>
          <small>{t('comingSoonMemories.timeLine', { time: date.time, zone: date.zone })}</small>
        </time>
      </div>
      <div className="home-opening__clock" role="timer" aria-live="off" aria-label={t('comingSoon.countdownLabel')}>
        {visibleUnits(precision).map(key => <span key={key}>
          <b>{countdown[key]}</b>
          <small>{t(labels[key])}</small>
        </span>)}
      </div>
    </div>
  )
}
