import type { ApiItemModifiers } from '../services/api'

export const ITEM_ELEMENTS = ['fire', 'water', 'wind', 'earth', 'holy', 'dark'] as const
export type ItemElement = (typeof ITEM_ELEMENTS)[number]

export interface ItemModifierParts {
  augment: [number, number] | null
  elements: Array<{ element: ItemElement; value: number }>
}

/** Augment e elementos com valor; null quando o item não tem nenhum modificador. */
export function itemModifierParts(modifiers?: Partial<ApiItemModifiers> | null): ItemModifierParts | null {
  if (!modifiers) return null
  const augment: [number, number] | null = modifiers.augment_option_1 || modifiers.augment_option_2
    ? [modifiers.augment_option_1 ?? 0, modifiers.augment_option_2 ?? 0]
    : null
  const elements = ITEM_ELEMENTS
    .map((element) => ({ element, value: modifiers[`element_${element}`] ?? 0 }))
    .filter((entry) => entry.value > 0)
  return augment || elements.length ? { augment, elements } : null
}

/** Os modificadores só entram no pedido quando existem, mantendo o contrato dos itens simples. */
export function modifiersPayload(modifiers?: ApiItemModifiers | null): { modifiers?: ApiItemModifiers } {
  return itemModifierParts(modifiers) ? { modifiers: modifiers! } : {}
}
