// @vitest-environment jsdom
import { act, cleanup, fireEvent, render, screen } from '@testing-library/react'
import { MemoryRouter, Link, Route, Routes } from 'react-router-dom'
import { afterEach, beforeEach, expect, it, vi } from 'vitest'

const tracking = vi.hoisted(() => ({
  trackPageView: vi.fn(),
  trackEngagement: vi.fn((_name: string, _params: { engaged_seconds: number; page_count: number }) => true),
}))
vi.mock('../../lib/tracking', () => tracking)
vi.mock('../../lib/cookieConsent', () => ({ hasMarketingConsent: () => true }))

import { resetEngagementForTesting } from '../../lib/engagement'
import { TrackingRouteListener } from './TrackingRouteListener'

beforeEach(() => {
  vi.useFakeTimers()
  resetEngagementForTesting()
  vi.spyOn(document, 'hasFocus').mockReturnValue(true)
  sessionStorage.clear()
  localStorage.clear()
  tracking.trackPageView.mockClear()
  tracking.trackEngagement.mockClear()
})

afterEach(() => {
  cleanup()
  resetEngagementForTesting()
  vi.restoreAllMocks()
  vi.useRealTimers()
})

function App() {
  return (
    <MemoryRouter initialEntries={['/']}>
      <TrackingRouteListener />
      <Routes>
        <Route path="/" element={<Link to="/downloads">downloads</Link>} />
        <Route path="/downloads" element={<p>page</p>} />
      </Routes>
    </MemoryRouter>
  )
}

it('counts the pages visited and sends QualifiedVisitor after 120 active seconds on two pages', () => {
  render(<App />)
  fireEvent.click(screen.getByText('downloads'))
  expect(tracking.trackPageView.mock.calls.map(([path]) => path)).toEqual(['/', '/downloads'])

  act(() => {
    for (let i = 0; i < 120; i++) {
      window.dispatchEvent(new Event('pointerdown'))
      vi.advanceTimersByTime(1_000)
    }
  })

  const names = tracking.trackEngagement.mock.calls.map(([name]) => name)
  expect(names).toEqual(['Engaged30s', 'Engaged60s', 'Engaged120s', 'QualifiedVisitor'])
  expect(tracking.trackEngagement).toHaveBeenLastCalledWith('QualifiedVisitor', { engaged_seconds: 120, page_count: 2 })
})

it('stops counting when the router unmounts', () => {
  const { unmount } = render(<App />)
  unmount()
  act(() => {
    for (let i = 0; i < 60; i++) {
      window.dispatchEvent(new Event('pointerdown'))
      vi.advanceTimersByTime(1_000)
    }
  })
  expect(tracking.trackEngagement).not.toHaveBeenCalled()
})
