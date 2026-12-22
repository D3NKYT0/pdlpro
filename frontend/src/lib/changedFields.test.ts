import { describe, expect, it } from 'vitest'
import { changedFields } from './changedFields'

describe('changedFields', () => {
  it('devolve só os campos alterados', () => {
    expect(changedFields({ name: 'PDL', slogan: 'Reino', max_level: 80 }, { name: 'PDL', slogan: 'Novo', max_level: 80 }))
      .toEqual({ slogan: 'Novo' })
  })

  it('compara objetos e listas pelo conteúdo, sem depender da ordem das chaves', () => {
    const baseline = { rates: { xp: 'x10', sp: 'x5' }, features: ['PvP'] }
    expect(changedFields(baseline, { rates: { sp: 'x5', xp: 'x10' }, features: ['PvP'] })).toEqual({})
    expect(changedFields(baseline, { rates: { sp: 'x5', xp: 'x20' }, features: ['PvP'] })).toEqual({ rates: { sp: 'x5', xp: 'x20' } })
    expect(changedFields(baseline, { rates: { xp: 'x10', sp: 'x5' }, features: ['PvP', 'Eventos'] })).toEqual({ features: ['PvP', 'Eventos'] })
  })

  it('trata null e valores ausentes como diferentes de texto vazio', () => {
    expect(changedFields<{ at: string | null; title?: string }>({ at: null }, { at: null, title: '' })).toEqual({ title: '' })
    expect(changedFields<{ at: string | null }>({ at: '2027-01-01' }, { at: null })).toEqual({ at: null })
  })

  it('sem baseline envia tudo', () => {
    expect(changedFields(null, { name: 'PDL' })).toEqual({ name: 'PDL' })
  })
})
