import { describe, expect, it } from 'vitest'
import { safeNavigationLink } from './safeLink'

describe('safeNavigationLink', () => {
  it.each([
    ['/panel/shop', { href: '/panel/shop', external: false }],
    ['https://l2.example/evento', { href: 'https://l2.example/evento', external: true }],
    ['http://l2.example/', { href: 'http://l2.example/', external: true }],
  ])('aceita %s', (raw, expected) => {
    expect(safeNavigationLink(raw)).toEqual(expected)
  })

  it.each([
    'javascript:alert(1)',
    ' JavaScript:alert(1)',
    'data:text/html,<script>alert(1)</script>',
    '//evil.example',
    '/\\evil.example',
    'java\tscript:alert(1)',
    'vbscript:msgbox',
    'evento',
    '',
    null,
  ])('recusa %s', (raw) => {
    expect(safeNavigationLink(raw)).toBeNull()
  })
})
