import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { useTranslation } from 'react-i18next'
import { Search } from 'lucide-react'
import { Card } from '../../ui/Card'
import { Button } from '../../ui/Button'
import { EmptyState, ErrorNotice, LoadingState } from '../../ui/Feedback'
import { staffVoteApi } from '../../../services/api'
import { formatDateTime } from '../../../lib/formatters'

/** Auditoria dos últimos resgates: quem, qual topsite, IP, destino e o que ganhou. */
export function VoteClaimsAudit() {
  const { t } = useTranslation('admin')
  const [search, setSearch] = useState('')
  const [query, setQuery] = useState('')
  const claims = useQuery({ queryKey: ['staff-vote-claims', query], queryFn: () => staffVoteApi.claims(query) })
  const rows = claims.data?.results ?? []
  return (
    <Card className="program-section">
      <h2>{t('vote.claims.title')}</h2>
      <form
        className="program-form vote-claims-search"
        role="search"
        onSubmit={(event) => {
          event.preventDefault()
          setQuery(search.trim())
        }}
      >
        <label>
          {t('vote.claims.search')}
          <input value={search} placeholder={t('vote.claims.placeholder')} onChange={(e) => setSearch(e.target.value)} />
        </label>
        <Button type="submit" variant="secondary" size="sm">
          <Search size={16} aria-hidden="true" />
          {t('vote.claims.submit')}
        </Button>
      </form>
      <ErrorNotice error={claims.error} />
      {claims.isPending ? <LoadingState /> : null}
      {claims.data && !rows.length ? <EmptyState>{t('vote.claims.empty')}</EmptyState> : null}
      {rows.length ? (
        <div className="vote-claims-table" role="region" aria-label={t('vote.claims.title')} tabIndex={0}>
          <table>
            <thead>
              <tr>
                <th>{t('vote.claims.when')}</th>
                <th>{t('vote.claims.user')}</th>
                <th>{t('vote.claims.topsite')}</th>
                <th>{t('vote.claims.ip')}</th>
                <th>{t('vote.claims.destination')}</th>
                <th>{t('vote.claims.rewards')}</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((row) => (
                <tr key={row.id}>
                  <td>{formatDateTime(row.created_at, 'short')}</td>
                  <td>{row.username}</td>
                  <td>{row.kind === 'combo' ? t('vote.claims.combo') : row.topsite}</td>
                  <td>{row.ip ?? '—'}</td>
                  <td>{row.delivered_to === 'bag' ? t('vote.claims.bag') : row.delivered_to}</td>
                  <td>{row.rewards.map((reward) => `${reward.quantity}× ${reward.name || reward.kind}`).join(', ') || '—'}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : null}
    </Card>
  )
}
