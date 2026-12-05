import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Card } from '../../ui/Card'
import { Button } from '../../ui/Button'
import { Toggle } from '../../ui/Toggle'
import { RewardsEditor } from '../../programs/RewardsEditor'
import type { StaffTopsite, StaffTopsiteInput, VoteProvider } from '../../../services/api'

const FIELD_KEYS = ['api_key', 'server_id', 'username'] as const

export function emptyTopsite(provider?: VoteProvider): StaffTopsiteInput {
  return {
    name: provider?.name ?? '',
    provider: provider?.code ?? 'l2jbrasil',
    enabled: true,
    position: 0,
    cooldown_hours: 12,
    banner_url: '',
    vote_url: '',
    check_url: '',
    success_pattern: '',
    server_id: '',
    username: '',
    api_key: '',
    rewards: [],
  }
}

/** Formulário de topsite: provedor do catálogo, credenciais, URLs opcionais e recompensas. */
export function TopsiteEditor({
  initial,
  editing,
  providers,
  busy,
  onSubmit,
  onCancel,
}: {
  initial: StaffTopsiteInput
  editing?: StaffTopsite
  providers: VoteProvider[]
  busy: boolean
  onSubmit: (data: StaffTopsiteInput) => void
  onCancel: () => void
}) {
  const { t } = useTranslation('admin')
  const [draft, setDraft] = useState<StaffTopsiteInput>(initial)
  const provider = providers.find((row) => row.code === draft.provider)
  const custom = draft.provider === 'custom'
  const set = <K extends keyof StaffTopsiteInput>(key: K, value: StaffTopsiteInput[K]) => setDraft((current) => ({ ...current, [key]: value }))
  const needs = (key: string) => custom || Boolean(provider?.requires.includes(key)) || Boolean(provider?.check_url.includes(`{${key}}`) || provider?.vote_url.includes(`{${key}}`))

  return (
    <Card className="program-section vote-topsite-editor">
      <h2>{editing ? t('vote.topsites.editTitle', { name: editing.name }) : t('vote.topsites.createTitle')}</h2>
      <form
        className="program-form"
        onSubmit={(event) => {
          event.preventDefault()
          const payload = { ...draft }
          if (!payload.api_key) delete payload.api_key
          onSubmit(payload)
        }}
      >
        <div className="program-fields">
          <label>
            {t('vote.topsites.provider')}
            <select
              value={draft.provider}
              onChange={(e) => {
                const next = providers.find((row) => row.code === e.target.value)
                setDraft((current) => ({
                  ...current,
                  provider: e.target.value,
                  name: !current.name || current.name === provider?.name ? (next?.name ?? current.name) : current.name,
                }))
              }}
            >
              {providers.map((row) => (
                <option key={row.code} value={row.code}>
                  {row.code === 'custom' ? t('vote.topsites.customProvider') : row.name}
                </option>
              ))}
            </select>
          </label>
          <label>
            {t('vote.topsites.name')}
            <input required maxLength={80} value={draft.name ?? ''} onChange={(e) => set('name', e.target.value)} />
          </label>
          <label>
            {t('vote.topsites.cooldown')}
            <input type="number" min={1} max={168} required value={draft.cooldown_hours ?? 12} onChange={(e) => set('cooldown_hours', Number(e.target.value))} />
          </label>
          <label>
            {t('vote.topsites.position')}
            <input type="number" min={0} max={9999} value={draft.position ?? 0} onChange={(e) => set('position', Number(e.target.value))} />
          </label>
          {FIELD_KEYS.filter(needs).map((key) =>
            key === 'api_key' ? (
              <label key={key}>
                {t('vote.topsites.apiKey')}
                <input
                  type="password"
                  autoComplete="new-password"
                  maxLength={300}
                  value={draft.api_key ?? ''}
                  placeholder={editing?.has_api_key ? t('vote.topsites.apiKeyKeep') : ''}
                  onChange={(e) => set('api_key', e.target.value)}
                />
              </label>
            ) : (
              <label key={key}>
                {t(`vote.topsites.${key === 'server_id' ? 'serverId' : 'username'}`)}
                <input maxLength={120} value={String(draft[key] ?? '')} onChange={(e) => set(key, e.target.value)} />
              </label>
            ),
          )}
          <label>
            {t('vote.topsites.banner')}
            <input type="text" maxLength={500} placeholder="https://…/banner.gif" value={draft.banner_url ?? ''} onChange={(e) => set('banner_url', e.target.value)} />
          </label>
        </div>
        {provider?.homepage ? (
          <small className="muted">
            {t('vote.topsites.providerHint', { identity: t(`vote.identity.${provider.identity}`) })}{' '}
            <a href={provider.homepage} target="_blank" rel="noopener noreferrer">{provider.homepage}</a>
          </small>
        ) : null}
        <details className="vote-advanced" open={custom}>
          <summary>{t('vote.topsites.advanced')}</summary>
          <p className="muted">{t('vote.topsites.placeholders')}</p>
          <div className="program-fields">
            <label>
              {t('vote.topsites.voteUrl')}
              <input maxLength={500} placeholder={provider?.vote_url || 'https://…'} value={draft.vote_url ?? ''} onChange={(e) => set('vote_url', e.target.value)} />
            </label>
            <label>
              {t('vote.topsites.checkUrl')}
              <input maxLength={500} required={custom} placeholder={provider?.check_url || 'https://…?ip={ip}'} value={draft.check_url ?? ''} onChange={(e) => set('check_url', e.target.value)} />
            </label>
            <label>
              {t('vote.topsites.successPattern')}
              <input maxLength={300} placeholder='json:result.isVoted=true' value={draft.success_pattern ?? ''} onChange={(e) => set('success_pattern', e.target.value)} />
            </label>
          </div>
          <small className="muted">{t('vote.topsites.successHint')}</small>
          {editing?.has_api_key ? (
            <Toggle label={t('vote.topsites.clearApiKey')} checked={Boolean(draft.clear_api_key)} onChange={(e) => set('clear_api_key', e.target.checked)} />
          ) : null}
        </details>
        <Toggle label={t('vote.topsites.enabled')} checked={draft.enabled !== false} onChange={(e) => set('enabled', e.target.checked)} />
        <RewardsEditor title={t('vote.topsites.rewards')} withChance value={draft.rewards ?? []} onChange={(rows) => set('rewards', rows)} />
        <div className="program-actions">
          <Button type="submit" busy={busy} busyLabel={t('chrome.saving')}>{t('chrome.save')}</Button>
          <Button variant="secondary" onClick={onCancel}>{t('gameContent.cancel')}</Button>
        </div>
      </form>
    </Card>
  )
}
