import type { MouseEvent } from 'react'
import { useTranslation } from 'react-i18next'
import type { ThemeClassicHomeLink } from '../../services/api'
import { ButtonLink } from '../ui/Button'
import { ThemeButtonLink } from '../themes/ThemeLink'

/**
 * Botões da Coming Soon. `actions === null` mantém Entrar/Downloads; uma lista do tema
 * (`pages.comingSoon.actions`) substitui os dois, e lista vazia não renderiza nada.
 * `onEnter` dispara junto do link para `/login` (cinemática da abertura clássica).
 */
export function LaunchActions({ actions, className, onEnter, compact = false }: {
  actions: ThemeClassicHomeLink[] | null
  className: string
  onEnter?: (event: MouseEvent<HTMLAnchorElement>) => void
  /** `memories` usa os tamanhos padrão; a clássica destaca o primeiro botão. */
  compact?: boolean
}) {
  const { t } = useTranslation('public')
  if (actions && !actions.length) return null
  const primarySize = compact ? undefined : 'lg'
  const secondarySize = compact ? undefined : 'md'
  const secondaryClass = compact ? undefined : 'launch-gate__secondary'
  return (
    <div className={className}>
      {actions ? actions.map((action, index) => (
        <ThemeButtonLink
          key={action.id}
          link={action}
          variant={index === 0 ? undefined : 'secondary'}
          size={index === 0 ? primarySize : secondarySize}
          className={index === 0 ? undefined : secondaryClass}
          onClick={action.to === '/login' ? onEnter : undefined}
        >
          {t(`comingSoonActions.${action.id}`, { defaultValue: action.id })}
        </ThemeButtonLink>
      )) : (
        <>
          <ButtonLink to="/login" size={primarySize} onClick={onEnter}>{t('nav.signIn')}</ButtonLink>
          <ButtonLink to="/downloads" variant="secondary" size={secondarySize} className={secondaryClass}>{t('nav.download')}</ButtonLink>
        </>
      )}
    </div>
  )
}
