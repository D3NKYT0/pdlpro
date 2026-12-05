import type { ReactNode } from 'react'
import { useTranslation } from 'react-i18next'
import { CheckCircle2, Crown, History, Layers, Medal } from 'lucide-react'
import { Card } from '../ui/Card'
import { EmptyState } from '../ui/Feedback'
import { Meter, RewardList } from '../programs/ProgramUI'
import type { VotePanel } from '../../services/api'
import { formatDateTime } from '../../lib/formatters'

function SectionHeading({ icon, eyebrow, title, aside }: { icon: ReactNode; eyebrow: string; title: string; aside?: ReactNode }) {
  return (
    <div className="progress-module-heading">
      <span>{icon}</span>
      <div>
        <span className="panel-eyebrow">{eyebrow}</span>
        <h2>{title}</h2>
      </div>
      {aside}
    </div>
  )
}

/** Bônus por votar em todos os topsites dentro da janela configurada. */
export function VoteComboCard({ combo }: { combo: NonNullable<VotePanel['combo']> }) {
  const { t } = useTranslation('panel')
  return (
    <Card className="battle-pass-card vote-combo">
      <SectionHeading
        icon={<Layers aria-hidden="true" />}
        eyebrow={t('vote.combo.eyebrow')}
        title={t('vote.combo.title')}
        aside={<b>{combo.progress}/{combo.total}</b>}
      />
      <p className="muted">{t('vote.combo.description', { hours: combo.window_hours })}</p>
      <Meter value={combo.progress} max={combo.total} />
      <RewardList rewards={combo.rewards} />
      {combo.claimed ? (
        <span className="pass-chip vote-combo-done"><CheckCircle2 aria-hidden="true" />{t('vote.combo.claimed')}</span>
      ) : null}
    </Card>
  )
}

/** Ranking mensal de votos (nome público e quantidade). */
export function VoteRankingCard({ ranking }: { ranking: VotePanel['ranking'] }) {
  const { t } = useTranslation('panel')
  return (
    <Card className="battle-pass-card vote-ranking">
      <SectionHeading icon={<Crown aria-hidden="true" />} eyebrow={t('vote.ranking.eyebrow')} title={t('vote.ranking.title')} />
      {ranking.length ? (
        <ol className="vote-ranking-list">
          {ranking.map((row) => (
            <li key={`${row.position}-${row.name}`} className={row.position <= 3 ? `is-top is-top-${row.position}` : ''}>
              <span className="vote-ranking-position">{row.position <= 3 ? <Medal aria-hidden="true" /> : null}{row.position}</span>
              <strong>{row.name}</strong>
              <span>{t('vote.ranking.votes', { count: row.votes })}</span>
            </li>
          ))}
        </ol>
      ) : (
        <EmptyState>{t('vote.ranking.empty')}</EmptyState>
      )}
    </Card>
  )
}

/** Últimos resgates do jogador com destino da entrega. */
export function VoteHistoryCard({ history }: { history: VotePanel['history'] }) {
  const { t } = useTranslation('panel')
  return (
    <Card className="battle-pass-card vote-history">
      <SectionHeading icon={<History aria-hidden="true" />} eyebrow={t('vote.history.eyebrow')} title={t('vote.history.title')} />
      {history.length ? (
        <div className="program-timeline">
          {history.map((row) => (
            <article key={row.id}>
              <CheckCircle2 size={18} aria-hidden="true" />
              <div>
                <strong>{row.kind === 'combo' ? t('vote.history.combo') : row.topsite}</strong>
                <small>
                  {formatDateTime(row.created_at)} ·{' '}
                  {row.delivered_to === 'bag' ? t('vote.history.toBag') : t('vote.history.toCharacter', { name: row.delivered_to })}
                </small>
                {row.rewards.length ? <RewardList rewards={row.rewards} /> : <small className="muted">{t('vote.history.noLuck')}</small>}
              </div>
            </article>
          ))}
        </div>
      ) : (
        <EmptyState>{t('vote.history.empty')}</EmptyState>
      )}
    </Card>
  )
}
