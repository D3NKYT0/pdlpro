import { useTranslation } from 'react-i18next'
import { CalendarCheck, ExternalLink, Gift, PauseCircle, Vote } from 'lucide-react'
import { PageHeader } from '../components/ui/PageHeader'
import { Card } from '../components/ui/Card'
import { Select } from '../components/ui/Select'
import { EmptyState, ErrorNotice, LoadingState } from '../components/ui/Feedback'
import { VoteSiteCard } from '../components/vote/VoteSiteCard'
import { VoteComboCard, VoteHistoryCard, VoteRankingCard } from '../components/vote/VoteSections'
import { useVotePanel } from '../components/vote/useVotePanel'
import { isApiError } from '../services/api'

/** Página de votos do jogador: vote nos topsites e resgate a recompensa no painel. */
export function VotePage() {
  const { t } = useTranslation('panel')
  const vote = useVotePanel()
  const data = vote.query.data
  const characterMode = data?.delivery_mode === 'character'
  const needsCharacter = characterMode && !vote.selected
  return (
    <div className="rewards-page vote-page">
      <PageHeader
        className="rewards-hero vote-hero"
        eyebrow={t('vote.eyebrow')}
        title={t('vote.title')}
        description={t('vote.description')}
        leading={<span className="rewards-hero-emblem"><Vote aria-hidden="true" /></span>}
        actions={data ? (
          <dl className="vote-hero-stats">
            <div><dt>{t('vote.stats.month')}</dt><dd>{data.stats.month}</dd></div>
            <div><dt>{t('vote.stats.total')}</dt><dd>{data.stats.total}</dd></div>
            <div><dt>{t('vote.stats.available')}</dt><dd>{data.stats.available}</dd></div>
          </dl>
        ) : null}
      />

      <ErrorNotice error={vote.query.error || vote.error} />
      {isApiError(vote.error) && vote.error.errorCode === 'VOTE_NOT_CONFIRMED' && typeof vote.error.details.ip === 'string' ? (
        <p className="muted vote-checked-ip">{t('vote.checkedIp', { ip: vote.error.details.ip })}</p>
      ) : null}
      {vote.query.isPending && <LoadingState />}

      {data && !data.enabled ? (
        <EmptyState icon={<PauseCircle size={28} aria-hidden="true" />}>{t('vote.disabled')}</EmptyState>
      ) : null}

      {data?.enabled ? (
        <>
          <ol className="vote-steps" aria-label={t('vote.steps.label')}>
            <li><ExternalLink aria-hidden="true" /><strong>{t('vote.steps.one')}</strong><span>{t('vote.steps.oneText')}</span></li>
            <li><Vote aria-hidden="true" /><strong>{t('vote.steps.two')}</strong><span>{t('vote.steps.twoText')}</span></li>
            <li><Gift aria-hidden="true" /><strong>{t('vote.steps.three')}</strong><span>{characterMode ? t('vote.steps.threeCharacter') : t('vote.steps.threeBag')}</span></li>
          </ol>

          {characterMode ? (
            <Card className="battle-pass-card vote-delivery">
              <label htmlFor="vote-character">{t('vote.delivery.label')}</label>
              {vote.characters.length ? (
                <Select
                  id="vote-character"
                  aria-label={t('vote.delivery.label')}
                  value={vote.selected ? `${vote.selected.login}:${vote.selected.char_id}` : ''}
                  options={vote.characters.map((row) => ({
                    value: `${row.login}:${row.char_id}`,
                    label: t('vote.delivery.option', { name: row.name, level: row.level, login: row.login }),
                  }))}
                  onChange={vote.selectCharacter}
                />
              ) : (
                <p className="muted">{t('vote.delivery.none')}</p>
              )}
              <small className="muted">{t('vote.delivery.offline')}</small>
            </Card>
          ) : null}

          {data.sites.length ? (
            <div className="vote-site-grid">
              {data.sites.map((site) => (
                <VoteSiteCard
                  key={site.id}
                  site={site}
                  now={vote.now}
                  opened={Boolean(vote.opened[site.id])}
                  busy={vote.claiming === site.id}
                  claimDisabled={Boolean(vote.claiming && vote.claiming !== site.id) || needsCharacter}
                  onOpen={vote.markOpened}
                  onClaim={(row) => void vote.claim(row)}
                />
              ))}
            </div>
          ) : (
            <EmptyState icon={<CalendarCheck size={28} aria-hidden="true" />}>{t('vote.empty')}</EmptyState>
          )}

          {data.combo ? <VoteComboCard combo={data.combo} /> : null}

          <div className="vote-columns">
            {data.ranking.length ? <VoteRankingCard ranking={data.ranking} /> : null}
            <VoteHistoryCard history={data.history} />
          </div>
        </>
      ) : null}
    </div>
  )
}
