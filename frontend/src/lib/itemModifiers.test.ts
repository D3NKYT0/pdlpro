import { describe, expect, it } from 'vitest'
import { itemModifierParts, modifiersPayload } from './itemModifiers'

const zero = { augment_option_1: 0, augment_option_2: 0, element_fire: 0, element_water: 0, element_wind: 0, element_earth: 0, element_holy: 0, element_dark: 0 }

describe('itemModifiers', () => {
  it('ignora itens sem modificadores', () => {
    expect(itemModifierParts(undefined)).toBeNull()
    expect(itemModifierParts(zero)).toBeNull()
    expect(modifiersPayload(zero)).toEqual({})
    expect(modifiersPayload(undefined)).toEqual({})
  })

  it('separa augment e elementos com valor, na ordem do jogo', () => {
    const armor = { ...zero, element_water: 120, element_earth: 120, element_holy: 120 }
    expect(itemModifierParts(armor)).toEqual({
      augment: null,
      elements: [{ element: 'water', value: 120 }, { element: 'earth', value: 120 }, { element: 'holy', value: 120 }],
    })
    expect(itemModifierParts({ ...zero, augment_option_2: 16285 })).toEqual({ augment: [0, 16285], elements: [] })
    expect(modifiersPayload(armor)).toEqual({ modifiers: armor })
  })
})
