import { useTranslation } from 'react-i18next'
import { Droplet, Flame, Gem, MoonStar, Mountain, Sparkles, Sun, Wind } from 'lucide-react'
import { itemModifierParts, type ItemElement } from '../../lib/itemModifiers'
import type { ApiItemDelivery } from '../../services/api'

type ModifierKind = ItemElement | 'enchant' | 'augment'
const modifierIcons = {
  enchant: Sparkles, augment: Gem, fire: Flame, water: Droplet,
  wind: Wind, earth: Mountain, holy: Sun, dark: MoonStar,
}

/** Rótulos compartilhados entre os detalhes do item e as opções nativas da loja. */
export function useItemModifierLabels() {
  const { t } = useTranslation('panel')
  return ({ modifiers, enchant = 0 }: ApiItemDelivery) => {
    const parts = itemModifierParts(modifiers)
    const labels: { kind: ModifierKind; label: string }[] = []
    if (enchant > 0) labels.push({ kind: 'enchant', label: t('inventory.bag.enchant', { enchant }) })
    if (parts?.augment) labels.push({
      kind: 'augment',
      label: t('inventory.modifiers.augment', { first: parts.augment[0], second: parts.augment[1] }),
    })
    for (const { element, value } of parts?.elements ?? []) {
      labels.push({ kind: element, label: t('inventory.modifiers.element', {
        element: t(`inventory.modifiers.elements.${element}`), value,
      }) })
    }
    return labels
  }
}

/** Exibe apenas as características presentes no exemplar. */
export function ItemModifiersSummary(props: ApiItemDelivery) {
  const { t } = useTranslation('panel')
  const labels = useItemModifierLabels()(props)
  if (!labels.length) return null
  return (
    <small className="inventory-item-modifiers" data-testid="item-modifiers">
      {labels.map(({ kind, label }) => {
        const Icon = modifierIcons[kind]
        return (
          <span className="item-modifier-chip" data-kind={kind} key={kind} title={kind === 'augment' ? label : undefined}>
            <Icon aria-hidden="true" />
            <span>{kind === 'augment' ? t('inventory.modifiers.augmented') : label}</span>
          </span>
        )
      })}
    </small>
  )
}
