// @vitest-environment jsdom
import { cleanup, render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import { CookieConsentProvider, useCookieConsent } from '../../contexts/CookieConsentContext'
import { MarketingSyncBridge } from './MarketingSyncBridge'
import { setMetaServerRelay } from '../../lib/tracking'
import { ATTRIBUTION_STORAGE_KEY } from '../../lib/attribution'
import { ENGAGEMENT_VISIT_KEY } from '../../lib/engagement'
import { trackingApi } from '../../services/api'

const auth = vi.hoisted(() => ({ user: null as null | { id: string } }))
vi.mock('../../contexts/AuthContext', () => ({ useAuth: () => auth }))
vi.mock('../../services/api', () => ({
  trackingApi: { sendMetaEvent: vi.fn(), syncState: vi.fn() },
}))
vi.mock('../../lib/tracking', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../../lib/tracking')>()),
  setMetaServerRelay: vi.fn(),
}))

const syncState = vi.mocked(trackingApi.syncState)
const sendMetaEvent = vi.mocked(trackingApi.sendMetaEvent)

function Controls() {
  const consent = useCookieConsent()
  return (
    <>
      <button onClick={consent.acceptAll}>accept</button>
      <button onClick={consent.rejectOptional}>reject</button>
    </>
  )
}

function mount() {
  const view = render(
    <CookieConsentProvider>
      <MarketingSyncBridge />
      <Controls />
    </CookieConsentProvider>,
  )
  return { user: userEvent.setup(), ...view }
}

beforeEach(() => {
  auth.user = { id: 'user-1' }
  syncState.mockResolvedValue({ marketing_consent: true, first_touch: null, last_touch: null })
  sendMetaEvent.mockResolvedValue({ queued: true, reason: '', event_id: 'x' })
  sessionStorage.setItem(
    ATTRIBUTION_STORAGE_KEY,
    JSON.stringify({
      first: { utm_source: 'instagram', captured_at: '2026-12-01T00:00:00.000Z' },
      last: { utm_source: 'instagram', captured_at: '2026-12-01T00:00:00.000Z' },
    }),
  )
})

afterEach(() => {
  cleanup()
  localStorage.clear()
  sessionStorage.clear()
  vi.clearAllMocks()
})

it('installs the server relay and removes it on unmount', async () => {
  const { unmount } = mount()
  const relay = vi.mocked(setMetaServerRelay).mock.calls[0][0]!
  sendMetaEvent.mockRejectedValueOnce(new Error('offline'))
  relay({ event_name: 'PageView', event_id: 'pv.12345678', marketing_consent: true, event_source_url: '' })
  expect(sendMetaEvent).toHaveBeenCalledTimes(1)
  unmount()
  expect(setMetaServerRelay).toHaveBeenLastCalledWith(null)
})

it('waits for a cookie decision before syncing anything', () => {
  mount()
  expect(syncState).not.toHaveBeenCalled()
})

it('syncs consent and attribution once after the player accepts cookies', async () => {
  const { user } = mount()
  await user.click(screen.getByText('accept'))

  await waitFor(() => expect(syncState).toHaveBeenCalledTimes(1))
  expect(syncState.mock.calls[0][0]).toMatchObject({
    marketing_consent: true,
    first_touch: { utm_source: 'instagram' },
    last_touch: { utm_source: 'instagram' },
  })
  expect(localStorage.getItem(ATTRIBUTION_STORAGE_KEY)).toContain('instagram')

  await user.click(screen.getByText('accept'))
  expect(syncState).toHaveBeenCalledTimes(1)
})

it('tells the server to forget signals when optional cookies are rejected', async () => {
  const { user } = mount()
  await user.click(screen.getByText('accept'))
  await waitFor(() => expect(syncState).toHaveBeenCalledTimes(1))
  localStorage.setItem(ENGAGEMENT_VISIT_KEY, '2026-12-29')

  await user.click(screen.getByText('reject'))

  await waitFor(() => expect(syncState).toHaveBeenCalledTimes(2))
  expect(syncState.mock.calls[1][0]).toEqual({ marketing_consent: false, first_touch: null, last_touch: null })
  expect(localStorage.getItem(ATTRIBUTION_STORAGE_KEY)).toBeNull()
  expect(localStorage.getItem(ENGAGEMENT_VISIT_KEY)).toBeNull()
})

it('does not sync for visitors and retries after a failed sync', async () => {
  auth.user = null
  const first = mount()
  await first.user.click(screen.getByText('accept'))
  expect(syncState).not.toHaveBeenCalled()
  first.unmount()

  auth.user = { id: 'user-1' }
  syncState.mockRejectedValueOnce(new Error('offline'))
  const second = mount()
  await waitFor(() => expect(syncState).toHaveBeenCalledTimes(1))
  second.rerender(
    <CookieConsentProvider>
      <MarketingSyncBridge />
      <Controls />
    </CookieConsentProvider>,
  )
  await second.user.click(screen.getByText('reject'))
  await waitFor(() => expect(syncState).toHaveBeenCalledTimes(2))
})
