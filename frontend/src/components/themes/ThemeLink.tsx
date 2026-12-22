import type { ReactNode } from 'react'
import { Link } from 'react-router-dom'
import { isExternalThemeLink } from '../../lib/pageStyles'
import type { ThemeClassicHomeLink } from '../../services/api'
import { ButtonLink, ExternalButtonLink } from '../ui/Button'

/** Link declarado pelo tema: `https://` abre em nova aba; o resto navega no SPA. */
export function ThemeLink({ link, children, className }: { link: Pick<ThemeClassicHomeLink, 'to'>; children: ReactNode; className?: string }) {
  if (isExternalThemeLink(link.to)) {
    return <a className={className} href={link.to} target="_blank" rel="noreferrer">{children}</a>
  }
  return <Link className={className} to={link.to}>{children}</Link>
}

type ButtonProps = Parameters<typeof ButtonLink>[0]

/** Mesmo contrato do `ThemeLink`, com a aparência compartilhada de botão. */
export function ThemeButtonLink({ link, children, onClick, ...appearance }: {
  link: Pick<ThemeClassicHomeLink, 'to'>
  children: ReactNode
} & Pick<ButtonProps, 'variant' | 'size' | 'className' | 'onClick'>) {
  if (isExternalThemeLink(link.to)) {
    return <ExternalButtonLink href={link.to} {...appearance}>{children}</ExternalButtonLink>
  }
  return <ButtonLink to={link.to} onClick={onClick} {...appearance}>{children}</ButtonLink>
}
