import { useMemo } from 'react'
import { useTranslation } from 'react-i18next'
import { formatLaunchDate } from '../../lib/formatters'
import { UNIT_KEYS, useLaunchCountdown } from './launch'
import './home-opening-countdown.css'

const labels = {
  days: 'comingSoon.unitDays', hours: 'comingSoon.unitHours',
  mins: 'comingSoon.unitMins', secs: 'comingSoon.unitSecs',
} as const

export function HomeOpeningCountdown({ target, timeZone }: { target: string; timeZone?: string | null }) {
  const { t, i18n } = useTranslation('public')
  const date = useMemo(() => formatLaunchDate(target, timeZone, 'long'), [target, timeZone, i18n.language])
  const countdown = useLaunchCountdown(date ? target : null)
  if (!date || countdown.finished) return null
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
        {UNIT_KEYS.map(key => <span key={key}>
          <b>{countdown[key]}</b>
          <small>{t(labels[key])}</small>
        </span>)}
      </div>
    </div>
  )
}
