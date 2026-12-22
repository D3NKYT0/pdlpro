// @vitest-environment jsdom
import '@testing-library/jest-dom/vitest'
import { act, cleanup, render, screen } from '@testing-library/react'
import { afterEach, expect, it, vi } from 'vitest'
import i18n from '../../i18n'
import { HomeOpeningCountdown } from './HomeOpeningCountdown'

const target = '2027-03-06T21:00:00Z'
const zone = 'America/Sao_Paulo'

afterEach(async () => {
  cleanup()
  vi.useRealTimers()
  await i18n.changeLanguage('pt')
})

it.each([['pt', 'Inauguração', '06 de março de 2027'], ['en', 'Grand opening', 'March 06, 2027'], ['es', 'Inauguración', '06 de marzo de 2027']])('exibe a abertura em %s e remove a faixa ao vencer', async (lang, label, date) => {
  await i18n.changeLanguage(lang)
  vi.useFakeTimers()
  vi.setSystemTime(Date.parse(target) - 1500)
  render(<HomeOpeningCountdown target={target} timeZone={zone} />)
  expect(screen.getByText(label)).toBeVisible()
  expect(screen.getByText(date)).toBeVisible()
  expect(screen.getByRole('timer')).toHaveTextContent('02')
  act(() => vi.advanceTimersByTime(500))
  expect(screen.getByRole('timer')).toHaveTextContent('01')
  act(() => vi.advanceTimersByTime(1000))
  expect(screen.queryByRole('timer')).not.toBeInTheDocument()
})

it('datas inválidas e anteriores mantêm o banner sem contagem', () => {
  vi.useFakeTimers()
  vi.setSystemTime(Date.parse(target) + 1)
  const view = render(<HomeOpeningCountdown target="inválido" timeZone={zone} />)
  expect(view.container).toBeEmptyDOMElement()
  view.rerender(<HomeOpeningCountdown target={target} timeZone={zone} />)
  expect(view.container).toBeEmptyDOMElement()
})
