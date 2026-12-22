import { useEffect, useState } from 'react'
import { DiscordIcon, FacebookIcon, InstagramIcon, WhatsAppIcon, YouTubeIcon } from '../BrandIcons'
import type { ApiServerInfo } from '../../services/api'

/** Peças da abertura (Coming Soon) compartilhadas pelos estilos clássico e `memories`. */

export type CountdownValue = { days: string; hours: string; mins: string; secs: string; finished: boolean }

export const UNIT_KEYS = ['days', 'hours', 'mins', 'secs'] as const
export type CountdownUnit = (typeof UNIT_KEYS)[number]

/** Unidades exibidas, de `days` até a precisão pedida pelo tema (padrão: segundos). */
export function visibleUnits(precision: CountdownUnit | null | undefined = 'secs'): readonly CountdownUnit[] {
  const end = UNIT_KEYS.indexOf(precision ?? 'secs')
  return end < 0 ? UNIT_KEYS : UNIT_KEYS.slice(0, end + 1)
}

/** Recalcula a diferença a cada chamada; nunca fica negativo. */
export function countdownValue(target: string | null | undefined, now = Date.now()): CountdownValue {
  const deadline = target ? Date.parse(target) : NaN
  if (!Number.isFinite(deadline)) {
    return { days: '--', hours: '--', mins: '--', secs: '--', finished: false }
  }
  const remaining = Math.max(0, deadline - now)
  const total = Math.ceil(remaining / 1000)
  const pad = (value: number) => String(Math.max(0, value)).padStart(2, '0')
  return {
    days: pad(Math.floor(total / 86400)),
    hours: pad(Math.floor((total % 86400) / 3600)),
    mins: pad(Math.floor((total % 3600) / 60)),
    secs: pad(total % 60),
    finished: remaining <= 0,
  }
}

export function useLaunchCountdown(target: string | null | undefined) {
  const [clock, setClock] = useState(() => ({ target, now: Date.now() }))
  useEffect(() => {
    const deadline = target ? Date.parse(target) : NaN
    if (!Number.isFinite(deadline)) return
    let timer: number
    const sync = () => {
      window.clearTimeout(timer)
      const now = Date.now()
      setClock({ target, now })
      const remaining = deadline - now
      if (remaining > 0 && !document.hidden) {
        timer = window.setTimeout(sync, remaining % 1000 || 1000)
      }
    }
    sync()
    document.addEventListener('visibilitychange', sync)
    return () => {
      window.clearTimeout(timer)
      document.removeEventListener('visibilitychange', sync)
    }
  }, [target])
  return countdownValue(target, clock.target === target ? clock.now : Date.now())
}

const GENERIC_TITLES = new Set(['em breve', 'coming soon', 'próximamente', 'proximamente'])

function sameText(left: string, right: string) {
  return left.trim().toLocaleLowerCase() === right.trim().toLocaleLowerCase()
}

export function resolveHeroTitle(info: ApiServerInfo, waitingKicker: string) {
  const configured = info.coming_soon_title?.trim() || ''
  const brand = info.name?.trim() || 'PDL PRO'
  if (!configured) return brand
  const normalized = configured.toLocaleLowerCase()
  if (GENERIC_TITLES.has(normalized) || normalized === waitingKicker.toLocaleLowerCase()) return brand
  return configured
}

export function resolveHeroSlogan(info: ApiServerInfo, title: string) {
  const slogan = info.slogan?.trim() || ''
  if (!slogan || sameText(slogan, title)) return ''
  return slogan
}

export function resolveHeroSubtitle(info: ApiServerInfo, title: string, slogan: string, fallback: string) {
  const candidates = [info.coming_soon_subtitle?.trim() || '', info.description?.trim() || '', fallback]
  return candidates.find((text) => text && !sameText(text, title) && !sameText(text, slogan)) || ''
}

/** Redes sociais configuradas no servidor, na ordem fixa da abertura. */
export function launchSocialLinks(info: ApiServerInfo, t: (key: string) => string) {
  return [
    { id: 'whatsapp', href: info.whatsapp_url?.trim(), label: t('comingSoon.socialWhatsapp'), Icon: WhatsAppIcon },
    { id: 'facebook', href: info.facebook_url?.trim(), label: t('comingSoon.socialFacebook'), Icon: FacebookIcon },
    { id: 'instagram', href: info.instagram_url?.trim(), label: t('comingSoon.socialInstagram'), Icon: InstagramIcon },
    { id: 'youtube', href: info.youtube_url?.trim(), label: t('comingSoon.socialYoutube'), Icon: YouTubeIcon },
    { id: 'discord', href: info.discord_url?.trim(), label: t('comingSoon.socialDiscord'), Icon: DiscordIcon },
  ].filter((item): item is typeof item & { href: string } => Boolean(item.href))
}
