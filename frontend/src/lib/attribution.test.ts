// @vitest-environment jsdom
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import {
  ATTRIBUTION_STORAGE_KEY,
  attributionSignature,
  captureAttribution,
  forgetPersistentAttribution,
  parseAttribution,
  readAttribution,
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

  it('tolerates corrupted storage', () => {
    sessionStorage.setItem(ATTRIBUTION_STORAGE_KEY, '{broken')
    expect(readAttribution()).toEqual({ first: null, last: null })
  })
})
