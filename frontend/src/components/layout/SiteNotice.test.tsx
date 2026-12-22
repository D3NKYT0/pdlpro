// @vitest-environment jsdom
import '@testing-library/jest-dom/vitest'
import { act, cleanup, render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, beforeAll, beforeEach, expect, it, vi } from 'vitest'
import i18n from '../../i18n'
import { SiteNotice } from './SiteNotice'

const UNTIL = Date.parse('2027-03-06T21:00:00Z')

beforeAll(() => {
  i18n.addResourceBundle('pt', 'public', { siteNotice: { launch: 'Abertura em 6 de março!' } }, true, true)
})

beforeEach(async () => {
  window.localStorage.clear()
  await i18n.changeLanguage('pt')
})

afterEach(() => {
  cleanup()
  vi.useRealTimers()
  window.localStorage.clear()
})

function mount(notice: Parameters<typeof SiteNotice>[0]['notice']) {
  return render(<MemoryRouter><SiteNotice notice={notice} /></MemoryRouter>)
}

it('mostra o texto do locale com link e lembra quando o visitante fecha', async () => {
  const user = userEvent.setup()
  const view = mount({ id: 'launch', to: '/news/abertura', until: null })
  expect(screen.getByRole('link', { name: 'Abertura em 6 de março!' })).toHaveAttribute('href', '/news/abertura')
  await user.click(screen.getByRole('button', { name: 'Fechar aviso' }))
  expect(screen.queryByRole('complementary', { name: 'Aviso do servidor' })).not.toBeInTheDocument()
  view.unmount()
  mount({ id: 'launch', to: null, until: null })
  expect(screen.queryByText('Abertura em 6 de março!')).not.toBeInTheDocument()
  cleanup()
  mount({ id: 'other', to: null, until: null })
  expect(screen.queryByRole('complementary')).not.toBeInTheDocument()
})

it('some sozinho na data de until', () => {
  vi.useFakeTimers()
  vi.setSystemTime(UNTIL - 1000)
  mount({ id: 'launch', to: null, until: UNTIL })
  expect(screen.getByRole('complementary', { name: 'Aviso do servidor' })).toHaveTextContent('Abertura em 6 de março!')
  act(() => vi.advanceTimersByTime(1000))
  expect(screen.queryByRole('complementary')).not.toBeInTheDocument()
})

it('não aparece sem aviso, sem texto no locale ou já vencido', () => {
  vi.useFakeTimers()
  vi.setSystemTime(UNTIL + 1)
  const view = mount(null)
  expect(view.container).toBeEmptyDOMElement()
  view.rerender(<MemoryRouter><SiteNotice notice={{ id: 'missing-text', to: null, until: null }} /></MemoryRouter>)
  expect(view.container).toBeEmptyDOMElement()
  view.rerender(<MemoryRouter><SiteNotice notice={{ id: 'launch', to: null, until: UNTIL }} /></MemoryRouter>)
  expect(view.container).toBeEmptyDOMElement()
})
