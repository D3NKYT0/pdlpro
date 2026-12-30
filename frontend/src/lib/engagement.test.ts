// @vitest-environment jsdom
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import * as cookieConsent from './cookieConsent'
import {
  ENGAGEMENT_SESSION_KEY,
  ENGAGEMENT_VISIT_KEY,
  forgetEngagementVisit,
  localDay,
  noteEngagementPage,
  resetEngagementForTesting,
  startEngagementTracking,
  type EngagementEmitter,
} from './engagement'

let visibility: DocumentVisibilityState = 'visible'
let focused = true

function activeFor(seconds: number) {
  for (let i = 0; i < seconds; i++) {
    window.dispatchEvent(new Event('pointerdown'))
    vi.advanceTimersByTime(1_000)
  }
}

function idleFor(seconds: number) {
  vi.advanceTimersByTime(seconds * 1_000)
}

function setVisibility(state: DocumentVisibilityState) {
  visibility = state
  document.dispatchEvent(new Event('visibilitychange'))
}

describe('eventos de permanência', () => {
  let emit: ReturnType<typeof vi.fn<EngagementEmitter>>
  let consent: ReturnType<typeof vi.spyOn>

  const fired = () => emit.mock.calls.map(([name]) => name)

  beforeEach(() => {
    vi.useFakeTimers()
    vi.setSystemTime(new Date(2026, 11, 30, 10, 0, 0))
    resetEngagementForTesting()
    sessionStorage.clear()
    localStorage.clear()
    visibility = 'visible'
    vi.spyOn(document, 'visibilityState', 'get').mockImplementation(() => visibility)
    focused = true
    vi.spyOn(document, 'hasFocus').mockImplementation(() => focused)
    consent = vi.spyOn(cookieConsent, 'hasMarketingConsent').mockReturnValue(true)
    emit = vi.fn<EngagementEmitter>(() => true)
    window.history.replaceState(null, '', '/')
  })

  afterEach(() => {
    resetEngagementForTesting()
    vi.restoreAllMocks()
    vi.useRealTimers()
    sessionStorage.clear()
    localStorage.clear()
  })

  it('dispara 30s, 60s, 120s e 180s de tempo ativo, cada um uma vez, com os contadores', () => {
    startEngagementTracking(emit)
    noteEngagementPage('/')

    activeFor(29)
    expect(fired()).toEqual([])
    activeFor(1)
    expect(fired()).toEqual(['Engaged30s'])
    expect(emit).toHaveBeenLastCalledWith('Engaged30s', { engaged_seconds: 30, page_count: 1 })

    activeFor(150)
    expect(fired()).toEqual(['Engaged30s', 'Engaged60s', 'Engaged120s', 'Engaged180s'])
    activeFor(60)
    expect(emit).toHaveBeenCalledTimes(4)
  })

  it('não conta o tempo parado nem com a aba escondida', () => {
    startEngagementTracking(emit)

    // Sem interação, o relógio para depois de 30s de inatividade.
    idleFor(120)
    expect(fired()).toEqual([])
    activeFor(5)
    expect(fired()).toEqual(['Engaged30s'])

    setVisibility('hidden')
    idleFor(300)
    setVisibility('visible')
    activeFor(20)
    expect(fired()).toEqual(['Engaged30s'])
    activeFor(10)
    expect(fired()).toEqual(['Engaged30s', 'Engaged60s'])
  })

  it('pausa quando a janela perde o foco e retoma na próxima interação', () => {
    startEngagementTracking(emit)
    activeFor(20)

    focused = false
    window.dispatchEvent(new Event('blur'))
    activeFor(60)
    expect(fired()).toEqual([])

    focused = true
    window.dispatchEvent(new Event('focus'))
    activeFor(9)
    expect(fired()).toEqual([])
    activeFor(1)
    expect(fired()).toEqual(['Engaged30s'])
  })

  it('soma o tempo entre páginas e depois de recarregar, sem repetir eventos da sessão', () => {
    startEngagementTracking(emit)
    activeFor(40)
    expect(fired()).toEqual(['Engaged30s'])

    // Recarregar a página: a memória some, o sessionStorage fica.
    resetEngagementForTesting()
    startEngagementTracking(emit)
    activeFor(15)
    expect(fired()).toEqual(['Engaged30s'])
    activeFor(5)
    expect(fired()).toEqual(['Engaged30s', 'Engaged60s'])
    expect(JSON.parse(sessionStorage.getItem(ENGAGEMENT_SESSION_KEY) ?? '{}').fired).toEqual(['Engaged30s', 'Engaged60s'])
  })

  it('QualifiedVisitor exige 120s ativos e duas páginas diferentes', () => {
    startEngagementTracking(emit)
    noteEngagementPage('/downloads?utm_source=x')
    noteEngagementPage('/downloads')
    activeFor(130)
    expect(fired()).not.toContain('QualifiedVisitor')

    noteEngagementPage('/register')
    activeFor(1)
    expect(fired()).toContain('QualifiedVisitor')
    expect(emit).toHaveBeenLastCalledWith('QualifiedVisitor', { engaged_seconds: 131, page_count: 2 })
  })

  it('com duas páginas, QualifiedVisitor não sai antes de 120s', () => {
    startEngagementTracking(emit)
    noteEngagementPage('/')
    noteEngagementPage('/downloads')
    activeFor(119)
    expect(fired()).not.toContain('QualifiedVisitor')
    activeFor(1)
    expect(fired()).toEqual(['Engaged30s', 'Engaged60s', 'Engaged120s', 'QualifiedVisitor'])
  })

  it('páginas fora do rastreamento não contam tempo nem página', () => {
    startEngagementTracking(emit)
    window.history.replaceState(null, '', '/reset-password/abc')
    noteEngagementPage('/reset-password/abc')
    activeFor(60)
    expect(fired()).toEqual([])
  })

  it('sem consentimento não envia; envia o que ficou pendente quando o visitante aceita', () => {
    consent.mockReturnValue(false)
    startEngagementTracking(emit)
    activeFor(65)
    expect(emit).not.toHaveBeenCalled()

    consent.mockReturnValue(true)
    activeFor(1)
    expect(fired()).toEqual(['Engaged30s', 'Engaged60s'])
  })

  it('tenta de novo quando o Pixel ainda não pôde receber', () => {
    emit.mockReturnValue(false)
    startEngagementTracking(emit)
    activeFor(31)
    expect(emit).toHaveBeenCalled()

    emit.mockClear()
    emit.mockReturnValue(true)
    activeFor(1)
    expect(fired()).toEqual(['Engaged30s'])
    activeFor(1)
    expect(fired()).toEqual(['Engaged30s'])
  })

  it('ReturningVisitor sai quando o visitante volta em outro dia, uma vez por sessão', () => {
    localStorage.setItem(ENGAGEMENT_VISIT_KEY, '2026-12-29')
    startEngagementTracking(emit)

    expect(fired()).toEqual(['ReturningVisitor'])
    expect(localStorage.getItem(ENGAGEMENT_VISIT_KEY)).toBe('2026-12-30')
    activeFor(2)
    expect(fired()).toEqual(['ReturningVisitor'])
  })

  it('primeira visita e volta no mesmo dia só guardam o dia', () => {
    startEngagementTracking(emit)
    expect(fired()).toEqual([])
    expect(localStorage.getItem(ENGAGEMENT_VISIT_KEY)).toBe('2026-12-30')

    resetEngagementForTesting()
    sessionStorage.clear()
    startEngagementTracking(emit)
    expect(fired()).toEqual([])
  })

  it('sem consentimento não guarda o dia da visita, e revogar apaga', () => {
    consent.mockReturnValue(false)
    startEngagementTracking(emit)
    activeFor(2)
    expect(localStorage.getItem(ENGAGEMENT_VISIT_KEY)).toBeNull()

    localStorage.setItem(ENGAGEMENT_VISIT_KEY, '2026-12-01')
    forgetEngagementVisit()
    expect(localStorage.getItem(ENGAGEMENT_VISIT_KEY)).toBeNull()
  })

  it('não grava o dia enquanto o envio do ReturningVisitor falha', () => {
    localStorage.setItem(ENGAGEMENT_VISIT_KEY, '2026-12-20')
    emit.mockReturnValue(false)
    startEngagementTracking(emit)
    expect(localStorage.getItem(ENGAGEMENT_VISIT_KEY)).toBe('2026-12-20')
  })

  it('ignora estado corrompido no sessionStorage', () => {
    sessionStorage.setItem(ENGAGEMENT_SESSION_KEY, '{nao-json')
    startEngagementTracking(emit)
    activeFor(30)
    expect(fired()).toEqual(['Engaged30s'])
  })

  it('usa o dia do calendário local', () => {
    expect(localDay(new Date(2027, 0, 5, 23, 59))).toBe('2027-01-05')
  })
})
