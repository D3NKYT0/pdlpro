import { useTranslation } from 'react-i18next'
import { ITEM_ELEMENTS } from '../../lib/itemModifiers'
import type { ApiItemDelivery, ApiItemModifiers } from '../../services/api'
import { ItemIcon } from '../ItemIcon'
import { ItemModifiersSummary } from '../inventory/ItemModifiersSummary'
import { Field } from '../ui/Field'

type Modifier = keyof ApiItemModifiers
const AUGMENT_FIELDS = ['augment_option_1', 'augment_option_2'] as const

export function ShopDeliveryFields({ itemId, name, fields, value, onChange }: {
  itemId: string
  name: string
  fields?: Modifier[]
  value: ApiItemDelivery
  onChange: (value: ApiItemDelivery) => void
}) {
  const { t } = useTranslation('admin')
  const { t: panel } = useTranslation('panel')
  const augment = AUGMENT_FIELDS.filter((key) => fields?.includes(key))
  const elements = ITEM_ELEMENTS.filter((element) => fields?.includes(`element_${element}`))

  function numberField(label: string, current: number | undefined, setValue: (next: number) => void) {
    return (
      <Field key={label}>
        {label}
        <input type="number" min={0} max={65535} value={current || ''} placeholder="0"
          onChange={(event) => setValue(Number(event.target.value))} />
      </Field>
    )
  }

  function modifierField(key: Modifier, label: string) {
    return numberField(label, value.modifiers?.[key], (next) => onChange({
      ...value, modifiers: { ...value.modifiers, [key]: next },
    }))
  }

  return (
    <fieldset className="shop-delivery-editor">
      <legend>{t('shop.delivery.title')}</legend>
      <div className="shop-delivery-layout">
        <div className="shop-delivery-inputs">
          <div className="shop-delivery-grid">
            {numberField(t('shop.delivery.enchant'), value.enchant, (enchant) => onChange({ ...value, enchant }))}
            {augment.map((key, index) => modifierField(key, t('shop.delivery.augmentOption', { number: index + 1 })))}
          </div>
          {augment.length > 0 && <small className="muted">{t('shop.delivery.augmentHint')}</small>}
          {elements.length > 0 && (
            <fieldset className="shop-delivery-elements">
              <legend>{t('shop.delivery.elements')}</legend>
              <small className="muted">{t('shop.delivery.elementHint')}</small>
              <div className="shop-delivery-grid">
                {elements.map((element) => modifierField(`element_${element}`, panel(`inventory.modifiers.elements.${element}`)))}
              </div>
            </fieldset>
          )}
        </div>
        <div className="shop-delivery-preview" aria-live="polite">
          <span className="panel-eyebrow">{t('shop.delivery.preview')}</span>
          {itemId && (
            <div className="shop-delivery-preview-item">
              <ItemIcon itemId={Number(itemId)} name={name} size={44} />
              <strong>{name || t('shop.itemFallback', { id: itemId })}</strong>
            </div>
          )}
          <ItemModifiersSummary {...value} />
        </div>
      </div>
    </fieldset>
  )
}
