import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Card } from '../../ui/Card'
import { Toggle } from '../../ui/Toggle'
import { RewardsEditor } from '../../programs/RewardsEditor'
import { AdminSaveBar } from '../../../pages/admin/AdminChrome'
import type { VoteSettings } from '../../../services/api'

/** Ajustes globais do vote: liga/desliga, entrega, trava por IP, combo e ranking. */
export function VoteSettingsForm({ value, busy, onSave }: { value: VoteSettings; busy: boolean; onSave: (data: VoteSettings) => void }) {
  const { t } = useTranslation('admin')
  const [draft, setDraft] = useState<VoteSettings>(value)
  const set = <K extends keyof VoteSettings>(key: K, next: VoteSettings[K]) => setDraft((current) => ({ ...current, [key]: next }))
  return (
    <Card className="program-section">
      <h2>{t('vote.settings.title')}</h2>
      <p className="muted">{t('vote.settings.description')}</p>
      <form
        className="program-form"
        onSubmit={(event) => {
          event.preventDefault()
          onSave(draft)
        }}
      >
        <div className="program-fields">
          <Toggle label={t('vote.settings.enabled')} checked={draft.enabled} onChange={(e) => set('enabled', e.target.checked)} />
          <Toggle label={t('vote.settings.ipLock')} checked={draft.ip_lock} onChange={(e) => set('ip_lock', e.target.checked)} />
          <Toggle label={t('vote.settings.ranking')} checked={draft.ranking_enabled} onChange={(e) => set('ranking_enabled', e.target.checked)} />
          <Toggle label={t('vote.settings.combo')} checked={draft.combo_enabled} onChange={(e) => set('combo_enabled', e.target.checked)} />
        </div>
        <div className="program-fields">
          <label>
            {t('vote.settings.delivery')}
            <select value={draft.delivery_mode} onChange={(e) => set('delivery_mode', e.target.value as VoteSettings['delivery_mode'])}>
              <option value="bag">{t('vote.settings.deliveryBag')}</option>
              <option value="character">{t('vote.settings.deliveryCharacter')}</option>
            </select>
          </label>
          <label>
            {t('vote.settings.timeout')}
            <input type="number" min={2} max={30} required value={draft.check_timeout} onChange={(e) => set('check_timeout', Number(e.target.value))} />
          </label>
          <label>
            {t('vote.settings.rankingSize')}
            <input type="number" min={3} max={50} required value={draft.ranking_size} onChange={(e) => set('ranking_size', Number(e.target.value))} />
          </label>
          {draft.combo_enabled ? (
            <label>
              {t('vote.settings.comboWindow')}
              <input type="number" min={1} max={168} required value={draft.combo_window_hours} onChange={(e) => set('combo_window_hours', Number(e.target.value))} />
            </label>
          ) : null}
        </div>
        <small className="muted">
          {draft.delivery_mode === 'character' ? t('vote.settings.deliveryCharacterHint') : t('vote.settings.deliveryBagHint')}
        </small>
        {draft.combo_enabled ? (
          <RewardsEditor title={t('vote.settings.comboRewards')} withChance value={draft.combo_rewards} onChange={(rows) => set('combo_rewards', rows)} />
        ) : null}
        <div className="program-actions">
          <AdminSaveBar saving={busy} />
        </div>
      </form>
    </Card>
  )
}
