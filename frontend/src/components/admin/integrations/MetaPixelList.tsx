import { useId, useState, type KeyboardEvent } from 'react'
import { useTranslation } from 'react-i18next'
import { Plus, Trash2 } from 'lucide-react'
import { Button } from '../../ui/Button'
import { Field } from '../../ui/Field'

const SEPARATORS = /[\s,;]+/
const PIXEL_ID = /^\d{5,20}$/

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
 * Lista de Pixel IDs da Meta no padrão de cadastro do painel: tabela com remoção por linha e
 * campo "Adicionar pixel". O valor continua sendo uma string única (`VITE_META_PIXEL_ID`),
 * gravada com vírgulas, então o backend e o rastreamento não mudam. A ordem da lista é a
 * mesma usada para parear tokens da Conversions API.
 */
export function MetaPixelList({ value, onChange, disabled = false }: {
  value: string
  onChange: (value: string) => void
  disabled?: boolean
}) {
  const { t } = useTranslation('admin')
  const ids = splitPixelIds(value)
  const [draft, setDraft] = useState('')
  const [error, setError] = useState('')
  const titleId = useId()

  const add = () => {
    const id = draft.trim()
    if (!PIXEL_ID.test(id)) { setError(t('integrations.analytics.metaPixels.invalid')); return }
    if (ids.includes(id)) { setError(t('integrations.analytics.metaPixels.duplicate')); return }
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

  return <div className="admin-integrations-stack" data-theme-part="meta-pixel-list">
    <h4 id={titleId}>{t('integrations.fields.VITE_META_PIXEL_ID')}</h4>
    {ids.length ? <div className="ui-table-container">
      <table className="ui-table" aria-labelledby={titleId}>
        <thead>
          <tr>
            <th>#</th>
            <th>{t('integrations.analytics.metaPixels.id')}</th>
            <th>{t('integrations.analytics.metaPixels.actions')}</th>
          </tr>
        </thead>
        <tbody>
          {ids.map((id, index) => <tr key={id}>
            <td>{index + 1}</td>
            <td><strong>{id}</strong>{PIXEL_ID.test(id) ? null : <span className="muted"> · {t('integrations.analytics.metaPixels.invalidSaved')}</span>}</td>
            <td>
              <Button type="button" size="sm" variant="danger" disabled={disabled}
                aria-label={t('integrations.analytics.metaPixels.remove', { id })} onClick={() => remove(id)}>
                <Trash2 aria-hidden="true" />
              </Button>
            </td>
          </tr>)}
        </tbody>
      </table>
    </div> : <p className="muted">{t('integrations.analytics.metaPixels.empty')}</p>}

    <div className="admin-integrations-subsection">
      <Field label={t('integrations.analytics.metaPixels.addLabel')} hint={t('integrations.analytics.metaPixels.addHint')} error={error || undefined}>
        <input inputMode="numeric" placeholder="123456789012345" value={draft} disabled={disabled}
          onChange={event => { setDraft(event.target.value); if (error) setError('') }} onKeyDown={onKeyDown} />
      </Field>
      <div>
        <Button type="button" disabled={disabled || !draft.trim()} onClick={add}>
          <Plus aria-hidden="true" /> {t('integrations.analytics.metaPixels.add')}
        </Button>
      </div>
    </div>
  </div>
}
