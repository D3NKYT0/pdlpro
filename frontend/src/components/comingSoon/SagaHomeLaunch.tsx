import { useEffect, useState } from 'react'
import { ChevronLeft, ChevronRight, Pause, Play } from 'lucide-react'
import { useTranslation } from 'react-i18next'
import { formatLaunchDate } from '../../lib/formatters'
import { comingSoonMusic, type ComingSoonMemoriesStyle } from '../../lib/pageStyles'
import { themeAsset } from '../../theme/assets'
import { useTheme } from '../../theme/ThemeProvider'
import { IconButton } from '../ui/Button'
import { LaunchMusicToggle } from './LaunchMusicToggle'
import { UNIT_KEYS, type CountdownValue } from './launch'
import { useLaunchMusic } from './useLaunchMusic'
import { useSceneCarousel } from './useSceneCarousel'
import './saga-home-launch.css'

/** The harbor is the existing hero. Photos are layered over it only for the launch. */
export function SagaHomeScenes({ style }: { style: ComingSoonMemoriesStyle }) {
  const { t } = useTranslation('public')
  const theme = useTheme()
  const soundtrack = comingSoonMusic(theme)
  const music = useLaunchMusic(soundtrack ? themeAsset(soundtrack) : null)
  const count = style.scenes.length + 1
  const carousel = useSceneCarousel(count)
  const { select } = carousel
  const requested = style.scenes[carousel.index - 1]?.id ?? 'porto'
  const [ready, setReady] = useState<Set<string>>(() => new Set())
  const [shown, setShown] = useState('porto')

  // Retain the last loaded scene until the requested photo is available.
  useEffect(() => {
    if (requested === 'porto' || ready.has(requested)) setShown(requested)
  }, [requested, ready])

  useEffect(() => {
    function followSceneLink() {
      const id = window.location.hash.slice(1)
      if (id === 'porto') select(0)
      const index = style.scenes.findIndex(scene => scene.id === id)
      if (index >= 0) select(index + 1)
    }
    followSceneLink()
    window.addEventListener('hashchange', followSceneLink)
    return () => window.removeEventListener('hashchange', followSceneLink)
  }, [select, style.scenes])

  const previous = (carousel.index + count - 1) % count
  return <>
    <div className="saga-home-scenes" aria-hidden="true" data-scene={shown}>
      <picture className={shown === 'porto' ? 'is-shown' : undefined}>
        <source media="(max-width: 600px)" srcSet={themeAsset('images/video-mobile-poster.jpg')} />
        <img src={themeAsset('images/home/launch/port.jpg')} alt="" />
      </picture>
      {style.scenes.map((scene, index) => {
        const warm = carousel.index === index + 1 || carousel.next === index + 1
        if (!warm && !ready.has(scene.id)) return null
        return <img key={scene.id} className={shown === scene.id ? 'is-shown' : undefined}
          data-scene={scene.id} src={themeAsset(scene.asset)} alt="" decoding="async"
          style={{ objectPosition: scene.focus }}
          onLoad={() => setReady(previous => new Set(previous).add(scene.id))} />
      })}
    </div>
    <div className="saga-home-scene-nav" role="group" aria-label={t('comingSoonMemories.galleryLabel')}>
      <span>{t(`sagaHomeLaunch.scenes.${shown}`)}</span>
      <div className="saga-home-scene-buttons">
        <IconButton label={t('sagaHomeLaunch.previous')} variant="secondary" size="sm" onClick={() => select(previous)}>
          <ChevronLeft aria-hidden="true" />
        </IconButton>
        <IconButton label={t(carousel.paused ? 'comingSoonMemories.playLabel' : 'comingSoonMemories.pauseLabel')}
          variant="secondary" size="sm" onClick={carousel.togglePaused}>
          {carousel.paused ? <Play aria-hidden="true" /> : <Pause aria-hidden="true" />}
        </IconButton>
        <IconButton label={t('sagaHomeLaunch.next')} variant="secondary" size="sm" onClick={() => select(carousel.next)}>
          <ChevronRight aria-hidden="true" />
        </IconButton>
        {music.enabled ? <LaunchMusicToggle playing={music.playing} onToggle={music.toggle} /> : null}
      </div>
    </div>
  </>
}

const unitKeys = {
  days: 'comingSoon.unitDays', hours: 'comingSoon.unitHours',
  mins: 'comingSoon.unitMins', secs: 'comingSoon.unitSecs',
}

export function SagaHomeCountdown({ target, timeZone, countdown }: {
  target: string; timeZone: string | null; countdown: CountdownValue
}) {
  const { t } = useTranslation('public')
  const opening = formatLaunchDate(target, timeZone)
  if (!opening) return null
  return <div className="saga-home-countdown">
    <div className="saga-home-countdown__date">
      <span className="saga-home-countdown__label">{t('sagaHomeLaunch.opening')}</span>
      <time dateTime={target}>
        <strong>{opening.date}</strong>
        <span>{t('comingSoonMemories.timeLine', { time: opening.time, zone: opening.zone })}</span>
      </time>
    </div>
    <div className="saga-home-countdown__clock" role="timer" aria-live="off" aria-label={t('comingSoon.countdownLabel')}>
      {UNIT_KEYS.map(key => <span key={key}>
        <b>{countdown[key]}</b>
        <small>{t(unitKeys[key])}</small>
      </span>)}
    </div>
  </div>
}
