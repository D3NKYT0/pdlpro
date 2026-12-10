// @vitest-environment jsdom
import { afterEach, describe, expect, it } from 'vitest'
import {
  forgetSensitiveParam,
  isTrackingBlockedPath,
  sanitizeTrackedPath,
  scrubSensitiveQuery,
  scrubSensitiveQueryForCurrentPath,
} from './trackingPrivacy'

afterEach(() => {
  window.history.replaceState(null, '', '/')
})

describe('trackingPrivacy', () => {
  it.each([
    ['/reset-password?token=x', true],
    ['/verify-email', true],
    ['/auth/callback/google?code=x', true],
    ['/reset-password-help', false],
    ['/panel/accounts', false],
    ['/', false],
  ])('classifica %s como bloqueada = %s', (path, blocked) => {
    expect(isTrackingBlockedPath(path)).toBe(blocked)
  })

  it('remove query, fragmento e identificadores de personagem', () => {
    expect(sanitizeTrackedPath('/panel/wallet?payment_return=abc#top')).toBe('/panel/wallet')
    expect(sanitizeTrackedPath('/panel/accounts/CONTA/123')).toBe('/panel/accounts/:login/:charId')
    expect(sanitizeTrackedPath('/painel/accounts/CONTA/123/')).toBe('/painel/accounts/:login/:charId')
    expect(sanitizeTrackedPath('/news/abertura')).toBe('/news/abertura')
    expect(sanitizeTrackedPath('/verify-email?token=x')).toBeNull()
  })

  it('tira o token da barra de endereço e guarda o valor no history.state', () => {
    window.history.replaceState({ usr: null, key: 'k', idx: 0 }, '', '/reset-password?token=SEGREDO&lang=en#f')

    expect(scrubSensitiveQueryForCurrentPath()).toEqual({ token: 'SEGREDO' })
    expect(window.location.search).toBe('?lang=en')
    expect(window.location.hash).toBe('#f')
    expect(window.location.href).not.toContain('SEGREDO')
    expect(window.history.state).toMatchObject({ key: 'k', idx: 0, pdlScrubbed: { token: 'SEGREDO' } })

    // Recarregar (URL já limpa) continua devolvendo o valor salvo.
    expect(scrubSensitiveQuery(['token'])).toEqual({ token: 'SEGREDO' })
  })

  it('fora das rotas sensíveis só remove o link_token', () => {
    window.history.replaceState(null, '', '/panel/accounts?link_token=SEGREDO&code=keep')

    expect(scrubSensitiveQueryForCurrentPath()).toEqual({ link_token: 'SEGREDO' })
    expect(window.location.search).toBe('?code=keep')
  })

  it('esquece um segredo consumido sem tocar nos demais', () => {
    window.history.replaceState(null, '', '/auth/callback/google?code=C&state=S')
    scrubSensitiveQueryForCurrentPath()

    forgetSensitiveParam('code')
    forgetSensitiveParam('inexistente')

    expect(scrubSensitiveQuery(['code', 'state'])).toEqual({ state: 'S' })
  })
})
