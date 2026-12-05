import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { useTranslation } from 'react-i18next'
import { History, Plus, Settings2, Trophy } from 'lucide-react'
import { Button } from '../../components/ui/Button'
import { Tabs } from '../../components/ui/Tabs'
import { ErrorNotice, LoadingState } from '../../components/ui/Feedback'
import { useProgramAction } from '../../components/programs/useProgramAction'
import { VoteSettingsForm } from '../../components/admin/vote/VoteSettingsForm'
import { TopsiteEditor, emptyTopsite } from '../../components/admin/vote/TopsiteEditor'
import { TopsiteList } from '../../components/admin/vote/TopsiteList'
import { VoteClaimsAudit } from '../../components/admin/vote/VoteClaimsAudit'
import { staffVoteApi, type StaffTopsite, type StaffTopsiteInput } from '../../services/api'
import { AdminHeader } from './AdminChrome'

type VoteTab = 'topsites' | 'settings' | 'claims'
const CONFIG_KEY = ['staff-vote'] as const
const INVALIDATE = [CONFIG_KEY, ['vote-panel']] as const

/** Configurador do vote reward: topsites, ajustes globais e auditoria dos resgates. */
export function AdminVotePage() {
  const { t } = useTranslation('admin')
  const [tab, setTab] = useState<VoteTab>('topsites')
  const [editor, setEditor] = useState<{ initial: StaffTopsiteInput; editing?: StaffTopsite } | null>(null)
  const config = useQuery({ queryKey: CONFIG_KEY, queryFn: staffVoteApi.config })
  const action = useProgramAction()
  const data = config.data

  function edit(site?: StaffTopsite) {
    if (!data) return
    if (!site) {
      setEditor({ initial: emptyTopsite(data.providers.find((row) => row.code === 'l2jbrasil')) })
      return
    }
    const { id: _id, has_api_key: _has, missing: _missing, stats: _stats, ...values } = site
    setEditor({ initial: { ...values, api_key: '' }, editing: site })
  }

  return (
    <div className="program-page vote-admin">
      <AdminHeader kicker={t('vote.kicker')} title={t('vote.title')} description={t('vote.description')} />
      <ErrorNotice error={config.error || action.error} />
      {config.isPending ? <LoadingState /> : null}
      {data ? (
        <>
          <dl className="vote-admin-totals">
            <div><dt>{t('vote.stats.today')}</dt><dd>{data.totals.today}</dd></div>
            <div><dt>{t('vote.stats.month')}</dt><dd>{data.totals.month}</dd></div>
            <div><dt>{t('vote.stats.total')}</dt><dd>{data.totals.total}</dd></div>
            <div><dt>{t('vote.stats.active')}</dt><dd>{data.topsites.filter((site) => site.enabled).length}</dd></div>
          </dl>
          <Tabs
            id="vote-admin"
            label={t('vote.tabsLabel')}
            value={tab}
            onChange={setTab}
            items={[
              { id: 'topsites', label: t('vote.tabs.topsites'), icon: <Trophy aria-hidden="true" /> },
              { id: 'settings', label: t('vote.tabs.settings'), icon: <Settings2 aria-hidden="true" /> },
              { id: 'claims', label: t('vote.tabs.claims'), icon: <History aria-hidden="true" /> },
            ]}
          />
          <div id={`vote-admin-panel-${tab}`} role="tabpanel" aria-labelledby={`vote-admin-tab-${tab}`} className="program-page">
            {tab === 'topsites' ? (
              <>
                <div className="program-section-heading">
                  <h2>{t('vote.topsites.title')}</h2>
                  <div className="program-actions">
                    <Button onClick={() => edit()}>
                      <Plus size={18} aria-hidden="true" />
                      {t('vote.topsites.add')}
                    </Button>
                  </div>
                </div>
                <p className="muted">{t('vote.topsites.description')}</p>
                {editor ? (
                  <TopsiteEditor
                    key={editor.editing?.id ?? 'new'}
                    initial={editor.initial}
                    editing={editor.editing}
                    providers={data.providers}
                    busy={action.busy}
                    onCancel={() => setEditor(null)}
                    onSubmit={(payload) => {
                      void action
                        .run(() => staffVoteApi.saveTopsite(payload, editor.editing?.id), t('vote.topsites.saved'), INVALIDATE)
                        .then((ok) => { if (ok) setEditor(null) })
                    }}
                  />
                ) : null}
                <TopsiteList
                  sites={data.topsites}
                  providers={data.providers}
                  busy={action.busy}
                  onEdit={edit}
                  onDelete={async (site) => {
                    await staffVoteApi.deleteTopsite(site.id)
                    if (editor?.editing?.id === site.id) setEditor(null)
                    await config.refetch()
                  }}
                />
              </>
            ) : tab === 'settings' ? (
              <VoteSettingsForm
                value={data.settings}
                busy={action.busy}
                onSave={(values) => void action.run(() => staffVoteApi.saveSettings(values), t('vote.settings.saved'), INVALIDATE)}
              />
            ) : (
              <VoteClaimsAudit />
            )}
          </div>
        </>
      ) : null}
    </div>
  )
}
