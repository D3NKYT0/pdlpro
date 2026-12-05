import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { AlertTriangle, CheckCircle2, CircleHelp, FlaskConical, Pencil, XCircle } from 'lucide-react'
import { Card } from '../../ui/Card'
import { Button } from '../../ui/Button'
import { EmptyState } from '../../ui/Feedback'
import { RewardList } from '../../programs/ProgramUI'
import { DeleteRecordButton } from '../DeleteRecordButton'
import { useAsyncAction } from '../../../hooks/useAsyncAction'
import { apiErrorMessage } from '../../../lib/errors'
import { staffVoteApi, type StaffTopsite, type TopsiteDiagnosis, type VoteProvider } from '../../../services/api'

function Diagnosis({ result }: { result: TopsiteDiagnosis }) {
  const { t } = useTranslation('admin')
  const Icon = result.voted === true ? CheckCircle2 : result.voted === false ? XCircle : CircleHelp
  const label = result.voted === true ? t('vote.test.voted') : result.voted === false ? t('vote.test.notVoted') : t('vote.test.unknown')
  return (
    <div className={`vote-diagnosis is-${String(result.voted)}`} role="status">
      <strong><Icon size={16} aria-hidden="true" /> {label}</strong>
      <small>HTTP {result.status || '—'} · {result.detail}</small>
      <code>{result.url}</code>
      {result.body ? <pre>{result.body}</pre> : null}
    </div>
  )
}

function TopsiteCard({ site, provider, busy, onEdit, onDelete }: {
  site: StaffTopsite
  provider?: VoteProvider
  busy: boolean
  onEdit: (site: StaffTopsite) => void
  onDelete: (site: StaffTopsite) => Promise<unknown>
}) {
  const { t } = useTranslation('admin')
  const [ip, setIp] = useState('')
  const [result, setResult] = useState<TopsiteDiagnosis | null>(null)
  const test = useAsyncAction()
  async function runTest() {
    setResult(null)
    const outcome = await test.run(() => staffVoteApi.testTopsite(site.id, ip.trim()))
    if (outcome.ok) setResult(outcome.value)
  }
  return (
    <Card as="article" className={`program-section program-record vote-topsite ${site.enabled ? 'is-active' : 'is-inactive'}`}>
      <header className="program-record-head">
        <div>
          <h3>{site.name}</h3>
          <span className={`program-status ${site.enabled ? 'status-available' : 'status-pending'}`}>
            {t(site.enabled ? 'gameContent.active' : 'gameContent.inactive')}
          </span>
        </div>
        <div className="program-actions">
          <Button size="sm" variant="secondary" disabled={busy} onClick={() => onEdit(site)}>
            <Pencil size={16} aria-hidden="true" />
            {t('gameContent.edit')}
          </Button>
          <DeleteRecordButton name={site.name} disabled={busy} onDelete={() => onDelete(site)} />
        </div>
      </header>
      <dl className="program-record-meta">
        <div><dt>{t('vote.topsites.provider')}</dt><dd>{provider?.code === 'custom' ? t('vote.topsites.customProvider') : provider?.name ?? site.provider}</dd></div>
        <div><dt>{t('vote.topsites.cooldown')}</dt><dd>{site.cooldown_hours}h</dd></div>
        <div><dt>{t('vote.stats.today')}</dt><dd>{site.stats.today}</dd></div>
        <div><dt>{t('vote.stats.month')}</dt><dd>{site.stats.month}</dd></div>
        <div><dt>{t('vote.stats.total')}</dt><dd>{site.stats.total}</dd></div>
        <div><dt>{t('vote.topsites.apiKey')}</dt><dd>{site.has_api_key ? t('vote.topsites.apiKeySet') : '—'}</dd></div>
      </dl>
      {site.missing.length ? (
        <p className="vote-missing" role="note">
          <AlertTriangle size={16} aria-hidden="true" />
          {t('vote.topsites.missing', { fields: site.missing.map((key) => t(`vote.fields.${key}`)).join(', ') })}
        </p>
      ) : null}
      {site.rewards.length ? <RewardList rewards={site.rewards} /> : <p className="muted">{t('vote.topsites.noRewards')}</p>}
      <div className="vote-test">
        <label>
          {t('vote.test.ip')}
          <input value={ip} placeholder={t('vote.test.ipPlaceholder')} onChange={(e) => setIp(e.target.value)} />
        </label>
        <Button size="sm" variant="secondary" busy={test.pending} busyLabel={t('vote.test.running')} onClick={() => void runTest()}>
          <FlaskConical size={16} aria-hidden="true" />
          {t('vote.test.run')}
        </Button>
      </div>
      {test.error ? <p className="ui-field-error" role="alert">{apiErrorMessage(test.error, t('vote.test.error'))}</p> : null}
      {result ? <Diagnosis result={result} /> : null}
    </Card>
  )
}

/** Topsites cadastrados com números, pendências de configuração e teste real da API. */
export function TopsiteList({ sites, providers, busy, onEdit, onDelete }: {
  sites: StaffTopsite[]
  providers: VoteProvider[]
  busy: boolean
  onEdit: (site: StaffTopsite) => void
  onDelete: (site: StaffTopsite) => Promise<unknown>
}) {
  const { t } = useTranslation('admin')
  if (!sites.length) return <EmptyState>{t('vote.topsites.empty')}</EmptyState>
  return (
    <div className="program-grid program-record-grid">
      {sites.map((site) => (
        <TopsiteCard
          key={site.id}
          site={site}
          provider={providers.find((row) => row.code === site.provider)}
          busy={busy}
          onEdit={onEdit}
          onDelete={onDelete}
        />
      ))}
    </div>
  )
}
