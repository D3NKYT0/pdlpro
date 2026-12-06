import { describe, expect, it } from 'vitest'
import { clockOffset, cooldownProgress, formatCountdown, remainingMs, topsiteMonogram } from './vote'

describe('vote helpers', () => {
  it('formata a contagem regressiva com dias quando necessário', () => {
    expect(formatCountdown(0)).toBe('00:00:00')
    expect(formatCountdown(-5)).toBe('00:00:00')
    expect(formatCountdown(3_723_000)).toBe('01:02:03')
    expect(formatCountdown(90_061_000)).toBe('1d 01:01:01')
    expect(formatCountdown(500)).toBe('00:00:01')
  })

  it('calcula o tempo restante e ignora datas inválidas', () => {
    const now = Date.parse('2026-12-05T12:00:00Z')
    expect(remainingMs('2026-12-05T13:00:00Z', now)).toBe(3_600_000)
    expect(remainingMs('2026-12-05T11:00:00Z', now)).toBe(0)
    expect(remainingMs(null, now)).toBe(0)
    expect(remainingMs('quando der', now)).toBe(0)
  })

  it('mede o progresso do intervalo do topsite', () => {
    const now = Date.parse('2026-12-05T12:00:00Z')
    expect(cooldownProgress('2026-12-05T18:00:00Z', 12, now)).toBe(50)
    expect(cooldownProgress(null, 12, now)).toBe(100)
    expect(cooldownProgress('2026-12-06T12:00:00Z', 12, now)).toBe(0)
  })

  it('compensa a diferença de relógio do servidor', () => {
    expect(clockOffset('2026-12-05T12:00:10Z', Date.parse('2026-12-05T12:00:00Z'))).toBe(10_000)
    expect(clockOffset(undefined, 0)).toBe(0)
  })
})


it.each([
  ['L2JBrasil', 'JB'],
  ['Top L2JBrasil', 'JB'],
  ['L2Topzone', 'TO'],
  ['Hopzone.net', 'HO'],
  ['L2Votes', 'VO'],
  ['L2Top.co', 'TO'],
  ['HotServers', 'HS'],
  ['L2RankZone', 'RZ'],
  ['L2Network', 'NE'],
  ['Top 4TeamBR', '4T'],
  ['L2', 'L2'],
  ['  ', '?'],
])('sigla do topsite %s → %s', (name, expected) => {
  expect(topsiteMonogram(name)).toBe(expected)
})
