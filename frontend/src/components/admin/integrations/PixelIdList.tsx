import { useId, useState, type KeyboardEvent } from 'react'
import { useTranslation } from 'react-i18next'
import { Plus, Trash2 } from 'lucide-react'
import { Button } from '../../ui/Button'
import { Field } from '../../ui/Field'
import type { ApiIntegrationPixelToken } from '../../../services/api'

const SEPARATORS = /[\s,;]+/

/** Formato aceito por plataforma; a mensagem de erro e a dica vêm do i18n da mesma chave. */
export const PIXEL_PLATFORMS = {
  meta: { setting: 'VITE_META_PIXEL_ID', pattern: /^\d{5,20}$/, placeholder: '123456789012345' },
  tiktok: { setting: 'VITE_TIKTOK_PIXEL_ID', pattern: /^[A-Z0-9]{5,40}$/, placeholder: 'CXXXXXXXXXXXXXXXXXXX' },
  ga4: { setting: 'VITE_GTAG_ID', pattern: /^GT?-[A-Z0-9]{4,30}$/, placeholder: 'G-XXXXXXXXXX' },
  gtm: { setting: 'VITE_GTM_ID', pattern: /^GTM-[A-Z0-9]{4,20}$/, placeholder: 'GTM-XXXXXXX' },
} as const
export type PixelPlatform = keyof typeof PIXEL_PLATFORMS

/** Lê o valor salvo (IDs separados por vírgula, ponto e vírgula ou espaço) como lista, sem repetir. */
export function splitPixelIds(raw: string): string[] {
  const ids: string[] = []
  for (const item of String(raw || '').split(SEPARATORS)) {
    const id = item.trim()
    if (id && !ids.includes(id)) ids.push(id)
  }
  return ids
}

/**
 * Lista de IDs (Meta Pixel, TikTok Pixel ou GA4) no padrão de cadastro do painel: tabela com
 * remoção por linha e campo "Adicionar". O valor continua sendo uma string única gravada com
 * vírgulas (`VITE_META_PIXEL_ID`, `VITE_TIKTOK_PIXEL_ID`, `VITE_GTAG_ID`), que o backend e o
 * rastreamento leem como lista. Cada evento vai para todos os IDs. Na Meta, a ordem é a usada
 * para parear tokens da Conversions API.
 */
export function PixelIdList({ platform, value, onChange, disabled = false, tokens }: {
  platform: PixelPlatform
  value: string
  onChange: (value: string) => void
  disabled?: boolean
  /** Só na Meta: token da Conversions API de cada pixel (estado salvo + o que foi digitado). */
  tokens?: {
    saved: ApiIntegrationPixelToken[]
    drafts: Record<string, string>
    onChange: (pixelId: string, token: string) => void
  }
}) {
  const { t } = useTranslation('admin')
  const { setting, pattern: PIXEL_ID, placeholder } = PIXEL_PLATFORMS[platform]
  const k = (key: string) => `integrations.analytics.pixelList.${key}`
  const ids = splitPixelIds(value)
  const [draft, setDraft] = useState('')
  const [error, setError] = useState('')
  const titleId = useId()

  const add = () => {
    const id = platform === 'meta' ? draft.trim() : draft.trim().toUpperCase()
    if (!PIXEL_ID.test(id)) { setError(t(k(`${platform}.invalid`))); return }
    if (ids.includes(id)) { setError(t('integrations.analytics.pixelList.duplicate')); return }
    onChange([...ids, id].join(','))
    setDraft('')
    setError('')
  }
  const remove = (id: string) => onChange(ids.filter(item => item !== id).join(','))
  const onKeyDown = (event: KeyboardEvent<HTMLInputElement>) => {
    if (event.key !== 'Enter') return
    event.preventDefault()
    add()
  }

  const renderToken = (id: string) => {
    if (!tokens) return null
    const saved = tokens.saved.find(item => item.pixel_id === id)
    const placeholder = !saved?.configured
      ? t('integrations.analytics.pixelList.tokenEmpty')
      : saved.shared
        ? t('integrations.analytics.pixelList.tokenShared', { fingerprint: saved.fingerprint })
        : t('integrations.analytics.pixelList.tokenSaved', { fingerprint: saved.fingerprint })
    return <input type="password" autoComplete="new-password" disabled={disabled}
      aria-label={t('integrations.analytics.pixelList.tokenFor', { id })} placeholder={placeholder}
      value={tokens.drafts[id] ?? ''} onChange={event => tokens.onChange(id, event.target.value)} />
  }

  return <div className="admin-integrations-stack" data-theme-part="pixel-id-list">
    <h4 id={titleId}>{t(`integrations.fields.${setting}`)}</h4>
    {ids.length ? <div className="ui-table-container">
      <table className="ui-table" aria-labelledby={titleId}>
        <thead>
          <tr>
            <th>#</th>
            <th>{t('integrations.analytics.pixelList.id')}</th>
            {tokens ? <th>{t('integrations.analytics.pixelList.token')}</th> : null}
            <th>{t('integrations.analytics.pixelList.actions')}</th>
          </tr>
        </thead>
        <tbody>
          {ids.map((id, index) => <tr key={id}>
            <td>{index + 1}</td>
            <td><strong>{id}</strong>{PIXEL_ID.test(id) ? null : <span className="muted"> · {t('integrations.analytics.pixelList.invalidSaved')}</span>}</td>
            {tokens ? <td>{renderToken(id)}</td> : null}
            <td>
              <Button type="button" size="sm" variant="danger" disabled={disabled}
                aria-label={t('integrations.analytics.pixelList.remove', { id })} onClick={() => remove(id)}>
                <Trash2 aria-hidden="true" />
              </Button>
            </td>
          </tr>)}
        </tbody>
      </table>
    </div> : <p className="muted">{t(k(`${platform}.empty`))}</p>}

    <div className="admin-integrations-subsection">
      <Field label={t(k(`${platform}.addLabel`))} hint={t(k(`${platform}.hint`))} error={error || undefined}>
        <input inputMode={platform === 'meta' ? 'numeric' : 'text'} placeholder={placeholder} value={draft} disabled={disabled}
          onChange={event => { setDraft(event.target.value); if (error) setError('') }} onKeyDown={onKeyDown} />
      </Field>
      <div>
        <Button type="button" disabled={disabled || !draft.trim()} onClick={add}>
          <Plus aria-hidden="true" /> {t(k(`${platform}.add`))}
        </Button>
      </div>
    </div>
  </div>
}
