import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { CheckCircle2, ExternalLink, Hourglass, Vote } from 'lucide-react'
import { Card } from '../ui/Card'
import { Button, ExternalButtonLink } from '../ui/Button'
import { RewardList } from '../programs/ProgramUI'
import { MicroResource } from '../programs/MicroResource'
import type { VoteSite } from '../../services/api'
import { cooldownProgress, formatCountdown, remainingMs, topsiteMonogram } from '../../lib/vote'

interface VoteSiteCardProps {
  site: VoteSite
  now: number
  opened: boolean
  busy: boolean
  claimDisabled?: boolean
  onOpen: (site: VoteSite) => void
  onClaim: (site: VoteSite) => void
}

/** Cartão de um topsite: banner, recompensas, link de voto, resgate e recarga do intervalo. */
export function VoteSiteCard({ site, now, opened, busy, claimDisabled = false, onOpen, onClaim }: VoteSiteCardProps) {
  const { t } = useTranslation('panel')
  const left = remainingMs(site.next_vote_at, now)
  const ready = left === 0
  const progress = cooldownProgress(site.next_vote_at, site.cooldown_hours, now)
  // Banner quebrado ou bloqueado (hotlink do topsite) volta para a sigla em vez de um vazio.
  const [bannerFailed, setBannerFailed] = useState(false)
  return (
    <Card as="article" className={`battle-pass-card vote-site ${ready ? 'is-ready' : 'is-cooling'}`} aria-label={site.name}>
      <div className="vote-site-banner">
        {site.banner_url && !bannerFailed ? (
          <img src={site.banner_url} alt="" loading="lazy" onError={() => setBannerFailed(true)} />
        ) : (
          <span className="vote-site-monogram" aria-hidden="true">{topsiteMonogram(site.name)}</span>
        )}
        <span className={`pass-chip vote-site-state ${ready ? 'is-ready' : ''}`}>
          {ready ? <CheckCircle2 aria-hidden="true" /> : <Hourglass aria-hidden="true" />}
          {ready ? t('vote.site.ready') : t('vote.site.cooling')}
        </span>
      </div>
      <header className="vote-site-heading">
        <h3>{site.name}</h3>
        <span className="muted">{t('vote.site.every', { hours: site.cooldown_hours })}</span>
      </header>
      {site.rewards.length ? (
        <RewardList rewards={site.rewards} />
      ) : (
        <p className="muted vote-site-empty">{t('vote.site.noRewards')}</p>
      )}
      {ready ? (
        <div className="vote-site-actions">
          <ExternalButtonLink href={site.vote_url} variant={opened ? 'secondary' : 'primary'} size="sm" onClick={() => onOpen(site)}>
            <ExternalLink aria-hidden="true" />
            {opened ? t('vote.site.voteAgain') : t('vote.site.vote')}
          </ExternalButtonLink>
          <MicroResource code="vote-claim">
            <Button
              variant={opened ? 'success' : 'secondary'}
              size="sm"
              busy={busy}
              busyLabel={t('vote.site.checking')}
              disabled={claimDisabled}
              onClick={() => onClaim(site)}
            >
              <Vote aria-hidden="true" />
              {t('vote.site.claim')}
            </Button>
          </MicroResource>
        </div>
      ) : (
        <div className="vote-site-timer" aria-live="off">
          <div className="progress-labels">
            <span>{t('vote.site.nextIn')}</span>
            <strong>{formatCountdown(left)}</strong>
          </div>
          <div
            className="progress-bar"
            role="progressbar"
            aria-label={t('vote.site.recharge', { name: site.name })}
            aria-valuenow={Math.round(progress)}
            aria-valuemin={0}
            aria-valuemax={100}
          >
            <i style={{ width: `${progress}%` }} />
          </div>
        </div>
      )}
      {ready && opened ? <p className="vote-site-hint">{t('vote.site.hint')}</p> : null}
    </Card>
  )
}
