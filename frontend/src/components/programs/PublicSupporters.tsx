import { useQuery } from '@tanstack/react-query'
import { useTranslation } from 'react-i18next'
import { useResourceControls } from '../../contexts/ResourceControlsContext'
import { programsApi } from '../../services/api'
import { themeImage } from '../../theme/assets'
import { ButtonLink, ExternalButtonLink } from '../ui/Button'
import { ErrorNotice, LoadingState } from '../ui/Feedback'
import './publicSupporters.css'

function initial(name: string) {
  return (name.trim()[0] || '?').toUpperCase()
}

/**
 * Vitrine compartilhada entre os templates da landing; só publica cadastros aprovados.
 * Usa a mesma moldura das seções inferiores da home (título com kicker, cartões em moldura
 * do tema e caixa de vazio), para não destoar do pacote ativo.
 */
export function PublicSupporters() {
  const { t } = useTranslation('public')
  const enabled = useResourceControls()
  const visible = enabled('supporters') && enabled('supporters-public')
  const query = useQuery({ queryKey: ['public-supporters'], queryFn: programsApi.publicSupporters,
    enabled: visible, refetchInterval: 30000 })
  if (!visible) return null
  const rows = query.data ?? []
  return <section className="home-supporters" aria-labelledby="public-supporters-title" data-theme-part="supporters">
    <div className="title container">
      <span>
        <img src={themeImage('icons/text.png')} alt="" />
        {t('supporters.kicker')}
      </span>
      <h2 id="public-supporters-title">{t('supporters.title')}</h2>
    </div>
    <p className="home-supporters-lead container">{t('supporters.description')}</p>

    {query.isPending && <div className="home-supporters-state container"><LoadingState>{t('supporters.loading')}</LoadingState></div>}
    {query.isError && <div className="home-supporters-state container"><ErrorNotice error={true} fallback={t('supporters.error')} /></div>}
    {query.isSuccess && !rows.length && <div className="home-empty container" data-theme-part="supporters-empty">
      <span className="home-crest" aria-hidden="true"><i className="fa-solid fa-handshake" /></span>
      <p>{t('supporters.empty')}</p>
    </div>}
    {rows.length > 0 && <ul className="home-supporters-grid container">
      {rows.map(row => <li className="home-supporter" key={row.id}>
        <div className="home-supporter-inner">
          {row.image
            ? <img className="home-supporter-avatar" src={row.image} alt="" loading="lazy" width="80" height="80" />
            : <span className="home-crest" aria-hidden="true"><span>{initial(row.name)}</span></span>}
          <h3>{row.name}</h3>
          {/^https?:\/\//i.test(row.channel_url) && <ExternalButtonLink appearance="image" variant="secondary" size="sm" href={row.channel_url} target="_blank" rel="noreferrer">{t('supporters.channel', { name: row.name })}</ExternalButtonLink>}
        </div>
      </li>)}
    </ul>}

    {enabled('supporters-apply') && <div className="home-supporters-apply container">
      <ButtonLink appearance="image" to="/panel/supporters">{t('supporters.apply')}</ButtonLink>
      <p>{t('supporters.process')}</p>
    </div>}
  </section>
}
