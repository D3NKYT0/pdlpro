// @vitest-environment jsdom
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import {
  ATTRIBUTION_STORAGE_KEY,
  attributionSignature,
  captureAttribution,
  forgetPersistentAttribution,
  parseAttribution,
  readAttribution,
  readMetaClick,
} from './attribution'
import * as cookieConsent from './cookieConsent'

const FIRST = new Date('2026-12-01T10:00:00.000Z')
const LATER = new Date('2026-12-05T10:00:00.000Z')

describe('attribution (UTMs e click IDs)', () => {
  beforeEach(() => {
    sessionStorage.clear()
    localStorage.clear()
    vi.spyOn(cookieConsent, 'hasAnalyticsConsent').mockReturnValue(false)
    vi.spyOn(cookieConsent, 'hasMarketingConsent').mockReturnValue(false)
  })

  afterEach(() => {
    vi.restoreAllMocks()
    sessionStorage.clear()
    localStorage.clear()
  })

  it('parses UTMs, click ids and an external referrer without its query string', () => {
    const touch = parseAttribution(
      'https://pdl.example/promo?utm_source=instagram&utm_campaign=lancamento&fbclid=IwAR_1&token=x',
      'https://l.instagram.com/redirect?u=secret',
      FIRST,
    )

    expect(touch).toMatchObject({
      utm_source: 'instagram',
      utm_campaign: 'lancamento',
      fbclid: 'IwAR_1',
      referrer: 'https://l.instagram.com/redirect',
      landing_path: '/promo',
      captured_at: FIRST.toISOString(),
    })
  })

  it('ignores direct visits, internal referrers and invalid URLs', () => {
    expect(parseAttribution('https://pdl.example/', '')).toBeNull()
    expect(parseAttribution('https://pdl.example/shop', 'https://pdl.example/home')).toBeNull()
    expect(parseAttribution('not a url')).toBeNull()
    expect(parseAttribution('https://pdl.example/', 'javascript:alert(1)')).toBeNull()
  })

  it('truncates oversized values', () => {
    const touch = parseAttribution(`https://pdl.example/?utm_source=${'a'.repeat(500)}`)
    expect(touch?.utm_source).toHaveLength(200)
  })

  it('keeps the first touch and replaces the last touch', () => {
    captureAttribution('https://pdl.example/?utm_source=instagram', '', FIRST)
    captureAttribution('https://pdl.example/?utm_source=youtube&utm_content=streamer', '', LATER)

    const state = readAttribution()
    expect(state.first?.utm_source).toBe('instagram')
    expect(state.last?.utm_source).toBe('youtube')
    expect(attributionSignature(state)).toBe(`${FIRST.toISOString()}|${LATER.toISOString()}`)
  })

  it('stays in the session until consent, then persists across visits', () => {
    captureAttribution('https://pdl.example/?utm_source=tiktok', '', FIRST)
    expect(localStorage.getItem(ATTRIBUTION_STORAGE_KEY)).toBeNull()
    expect(sessionStorage.getItem(ATTRIBUTION_STORAGE_KEY)).toContain('tiktok')

    vi.spyOn(cookieConsent, 'hasMarketingConsent').mockReturnValue(true)
    captureAttribution('https://pdl.example/panel', '', LATER)
    expect(localStorage.getItem(ATTRIBUTION_STORAGE_KEY)).toContain('tiktok')

    forgetPersistentAttribution()
    expect(localStorage.getItem(ATTRIBUTION_STORAGE_KEY)).toBeNull()
  })

  it('merges session and persistent copies picking the oldest first touch', () => {
    const touch = (source: string, at: Date) => ({ utm_source: source, captured_at: at.toISOString() })
    localStorage.setItem(ATTRIBUTION_STORAGE_KEY, JSON.stringify({ first: touch('google', FIRST), last: touch('google', FIRST) }))
    sessionStorage.setItem(ATTRIBUTION_STORAGE_KEY, JSON.stringify({ first: touch('discord', LATER), last: touch('discord', LATER) }))

    const state = readAttribution()
    expect(state.first?.utm_source).toBe('google')
    expect(state.last?.utm_source).toBe('discord')
  })

  it('keeps the ad click after SPA navigation, reload and an OAuth round trip', () => {
    captureAttribution('https://pdl.example/?fbclid=IwAR_real&utm_source=meta', 'https://l.facebook.com/', FIRST)
    // Aceite dos cookies em outra página: a URL mudou, mas document.referrer é o mesmo.
    captureAttribution('https://pdl.example/register', 'https://l.facebook.com/', LATER)
    captureAttribution('https://pdl.example/auth/callback/google', 'https://accounts.google.com/', LATER)

    expect(readAttribution().last).toMatchObject({ fbclid: 'IwAR_real', utm_source: 'meta', captured_at: FIRST.toISOString() })
    expect(readMetaClick(LATER.getTime())).toEqual({ fbclid: 'IwAR_real', captured_at: FIRST.toISOString() })
  })

  it('keeps the click when a later campaign has no fbclid, replaces it on a new click and expires in 90 days', () => {
    captureAttribution('https://pdl.example/?fbclid=IwAR_old', '', FIRST)
    captureAttribution('https://pdl.example/?utm_source=youtube', '', LATER)
    expect(readAttribution().last?.utm_source).toBe('youtube')
    expect(readMetaClick(LATER.getTime())?.fbclid).toBe('IwAR_old')
    expect(readMetaClick(FIRST.getTime() + 91 * 86_400_000)).toBeNull()

    captureAttribution('https://pdl.example/?fbclid=IwAR_new', '', LATER)
    expect(readMetaClick(LATER.getTime())?.fbclid).toBe('IwAR_new')
  })

  it('a new session coming from another site replaces the last origin', () => {
    vi.spyOn(cookieConsent, 'hasMarketingConsent').mockReturnValue(true)
    captureAttribution('https://pdl.example/?utm_source=meta', '', FIRST)
    sessionStorage.clear()
    captureAttribution('https://pdl.example/', 'https://www.google.com/', LATER)
    expect(readAttribution().last).toMatchObject({ utm_source: '', referrer: 'https://www.google.com/' })
  })

  it('never cuts an fbclid: keeps it whole up to the server limit and drops it above', () => {
    const long = `IwY2${'aB'.repeat(200)}`
    expect(parseAttribution(`https://pdl.example/?fbclid=${long}`)?.fbclid).toBe(long)
    expect(parseAttribution(`https://pdl.example/?fbclid=${'a'.repeat(501)}`)).toBeNull()
  })

  it('tolerates corrupted storage', () => {
    sessionStorage.setItem(ATTRIBUTION_STORAGE_KEY, '{broken')
    expect(readAttribution()).toEqual({ first: null, last: null })
  })
})
