// @vitest-environment jsdom
import '@testing-library/jest-dom/vitest'
import { act, cleanup, fireEvent, render, screen } from '@testing-library/react'
import { I18nextProvider } from 'react-i18next'
import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import i18n from '../../i18n'
import type { ComingSoonMemoriesStyle } from '../../lib/pageStyles'
import { countdownValue } from './launch'
import { SagaHomeCountdown, SagaHomeScenes } from './SagaHomeLaunch'

vi.mock('../../theme/ThemeProvider', () => ({
  useTheme: () => ({ pages: { comingSoon: { music: 'audio/dion-theme.mp3' } } }),
}))

const style: ComingSoonMemoriesStyle = {
  autoplay: 'respect-motion', background: null, timeZone: 'America/Sao_Paulo',
  scenes: [{ id: 'valakas', asset: 'images/memories/valakas.jpg', focus: '38% 28%' }],
}
const target = '2027-03-06T21:00:00Z'
const countdown = countdownValue(target, Date.parse('2027-03-04T20:00:00Z'))
const labels = {
  pt: { opening: 'Inauguração', previous: 'Cena anterior', next: 'Próxima cena', scenes: { porto: 'O porto', valakas: 'A batalha por Valakas' } },
  en: { opening: 'Grand opening', previous: 'Previous scene', next: 'Next scene', scenes: { porto: 'The harbor', valakas: 'The battle for Valakas' } },
  es: { opening: 'Inauguración', previous: 'Escena anterior', next: 'Siguiente escena', scenes: { porto: 'El puerto', valakas: 'La batalla por Valakas' } },
}
let testI18n: typeof i18n

beforeEach(async () => {
  vi.useFakeTimers()
  testI18n = i18n.cloneInstance({ forkResourceStore: true, initAsync: false })
  for (const [lang, sagaHomeLaunch] of Object.entries(labels)) {
    testI18n.addResourceBundle(lang, 'public', { sagaHomeLaunch }, true, true)
  }
  await testI18n.changeLanguage('pt')
})

afterEach(() => {
  cleanup()
  vi.useRealTimers()
  vi.unstubAllGlobals()
  window.history.replaceState(null, '', '/')
})

function mount() {
  return render(<I18nextProvider i18n={testI18n}>
    <SagaHomeScenes style={style} />
    <SagaHomeCountdown target={target} timeZone={style.timeZone} countdown={countdown} />
  </I18nextProvider>)
}

function loadValakas(container: HTMLElement) {
  const photo = container.querySelector('img[data-scene="valakas"]')!
  expect(photo).toHaveAttribute('src', expect.stringContaining('/valakas.jpg'))
  fireEvent.load(photo)
  return photo
}

it('keeps the previous scene while loading, changes every five seconds, and allows pausing and manual selection', () => {
  const { container } = mount()
  expect(screen.getByText('O porto')).toBeVisible()
  act(() => vi.advanceTimersByTime(5000))
  expect(screen.getByText('O porto')).toBeVisible()
  expect(loadValakas(container)).toHaveClass('is-shown')
  expect(screen.getByText('A batalha por Valakas')).toBeVisible()
  fireEvent.click(screen.getByRole('button', { name: 'Pausar a troca automática das imagens' }))
  act(() => vi.advanceTimersByTime(15000))
  expect(screen.getByText('A batalha por Valakas')).toBeVisible()
  fireEvent.click(screen.getByRole('button', { name: labels.pt.previous }))
  expect(screen.getByText('O porto')).toBeVisible()
  fireEvent.click(screen.getByRole('button', { name: labels.pt.next }))
  expect(screen.getByText('A batalha por Valakas')).toBeVisible()
  fireEvent.click(screen.getByRole('button', { name: 'Iniciar a troca automática das imagens' }))
  act(() => vi.advanceTimersByTime(5000))
  expect(screen.getByText('O porto')).toBeVisible()
})

it('localizes the active scene, opening and controls without restarting the carousel', async () => {
  window.history.replaceState(null, '', '/#valakas')
  const { container } = mount()
  loadValakas(container)
  for (const [lang, copy] of Object.entries(labels)) {
    await act(async () => { await testI18n.changeLanguage(lang) })
    expect(screen.getByText(copy.scenes.valakas)).toBeVisible()
    expect(screen.getByText(copy.opening)).toBeVisible()
    expect(screen.getByRole('button', { name: copy.next })).toBeVisible()
    expect(screen.getByRole('button', { name: copy.previous })).toBeVisible()
    expect(screen.getByRole('timer')).toHaveTextContent('02')
    expect(container.querySelector('time')).toHaveAttribute('datetime', target)
  }
})

it('starts manually with reduced motion and releases the optional soundtrack on unmount', async () => {
  vi.stubGlobal('matchMedia', () => ({ matches: true }))
  const player = {
    paused: true,
    play: vi.fn(async () => { player.paused = false }),
    pause: vi.fn(() => { player.paused = true }),
  }
  const sources: string[] = []
  vi.stubGlobal('Audio', class { constructor(src: string) { sources.push(src); return player } })
  const { unmount } = mount()
  act(() => vi.advanceTimersByTime(10000))
  expect(screen.getByRole('button', { name: 'Iniciar a troca automática das imagens' })).toBeVisible()
  expect(screen.getByText('O porto')).toBeVisible()
  await act(async () => { fireEvent.click(screen.getByRole('button', { name: 'Ligar a música' })) })
  expect(sources).toEqual([expect.stringContaining('/audio/dion-theme.mp3')])
  expect(screen.getByRole('button', { name: 'Desligar a música' })).toHaveAttribute('aria-pressed', 'true')
  unmount()
  expect(player.pause).toHaveBeenCalled()
})
