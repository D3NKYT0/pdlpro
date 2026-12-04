import type { ApiItemModifiers } from '../../services/api'

export interface PanelItemAction {
  mode: 'trade' | 'deposit'
  recordId: string
  inventoryId: string
  originAccount: string
  originCharacter: string
  itemId: number
  itemName: string
  availableQuantity: number
  enchant: number
  modifiers?: ApiItemModifiers
}

export const INVENTORY_TABS = ['characters', 'bag'] as const
export type InventoryTab = (typeof INVENTORY_TABS)[number]
