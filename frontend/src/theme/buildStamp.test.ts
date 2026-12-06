import { expect, it } from 'vitest'
import { withBuildStamp } from './assets'

it('versions built-in /theme/ stylesheets so a deploy busts browser and CDN caches', () => {
  expect(withBuildStamp('/theme/pages/panel.css', 'abc123')).toBe('/theme/pages/panel.css?v=abc123')
  expect(withBuildStamp('/theme/default/css/main.css?x=1', 'abc123')).toBe('/theme/default/css/main.css?x=1&v=abc123')
})

it('leaves theme package, external and unstamped URLs untouched', () => {
  expect(withBuildStamp('/media/themes/l2-nightmare/1.8.9-4d44/theme.css', 'abc123')).toBe(
    '/media/themes/l2-nightmare/1.8.9-4d44/theme.css',
  )
  expect(withBuildStamp('https://fonts.googleapis.com/css2?family=X', 'abc123')).toBe('https://fonts.googleapis.com/css2?family=X')
  expect(withBuildStamp('/theme/pages/panel.css', '')).toBe('/theme/pages/panel.css')
})
