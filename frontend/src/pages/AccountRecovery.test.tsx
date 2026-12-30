// @vitest-environment jsdom
import '@testing-library/jest-dom/vitest'
import { StrictMode } from 'react'
import { cleanup, render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter, Route, Routes, useLocation } from 'react-router-dom'
import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import type { ReactElement } from 'react'
import toast from 'react-hot-toast'
import { ApiError, authApi } from '../services/api'
import { ForgotPasswordPage } from './ForgotPasswordPage'
import { ResetPasswordPage } from './ResetPasswordPage'
import { VerifyEmailPage } from './VerifyEmailPage'
import { OAuthCallbackPage } from './OAuthCallbackPage'
import { scrubSensitiveQueryForCurrentPath } from '../lib/trackingPrivacy'

const trackRegistration = vi.hoisted(() => vi.fn())
vi.mock('../lib/tracking', async original => ({ ...await original<object>(), trackRegistration }))
const refreshUser = vi.hoisted(() => vi.fn().mockResolvedValue(undefined))
vi.mock('../contexts/AuthContext', () => ({ useAuth: () => ({ refreshUser }) }))
vi.mock('react-hot-toast', () => ({ default: { success: vi.fn(), error: vi.fn() } }))
vi.mock('../services/domain/auth.service', async original => ({ ...await original<object>(), authApi: { requestPasswordReset: vi.fn(), confirmPasswordReset: vi.fn(), verifyEmail: vi.fn(), completeOAuth: vi.fn() } }))
beforeEach(() => { vi.resetAllMocks() })
afterEach(cleanup)
function Location() { const location = useLocation(); return <><h1>{location.pathname}</h1><output>{location.state?.oauthChallenge}</output></> }
function mount(page: ReactElement, url = '/start', path = '/start') {
  render(<MemoryRouter initialEntries={[url]}><Routes><Route path={path} element={page} /><Route path="*" element={<Location />} /></Routes></MemoryRouter>)
  return userEvent.setup()
}

it('recuperação de senha usa mensagem que não revela existência da conta', async () => {
  vi.mocked(authApi.requestPasswordReset).mockResolvedValue({ sent: true })
  const user = mount(<ForgotPasswordPage />)
  await user.type(screen.getByLabelText('Seu e-mail'), 'hero@test.dev')
  await user.click(screen.getByRole('button', { name: 'Enviar instruções' }))
  expect(authApi.requestPasswordReset).toHaveBeenCalledWith('hero@test.dev')
  expect(toast.success).toHaveBeenCalledWith('Se o e-mail existir, enviamos o link de redefinição.')
})
it('falha de recuperação permanece no formulário', async () => {
  vi.mocked(authApi.requestPasswordReset).mockRejectedValue(new ApiError('Aguarde', 429, 'RATE_LIMIT'))
  const user = mount(<ForgotPasswordPage />)
  await user.type(screen.getByLabelText('Seu e-mail'), 'hero@test.dev')
  await user.click(screen.getByRole('button', { name: 'Enviar instruções' }))
  expect(toast.error).toHaveBeenCalledWith('Aguarde')
  expect(screen.getByLabelText('Seu e-mail')).toHaveValue('hero@test.dev')
})
it('link sem token não permite redefinir senha', () => {
  mount(<ResetPasswordPage />)
  expect(screen.getByRole('button', { name: 'Salvar senha' })).toBeDisabled()
  expect(screen.getByText('Link inválido.')).toBeVisible()
  expect(authApi.confirmPasswordReset).not.toHaveBeenCalled()
})
it('redefinição bloqueia envio quando senhas não conferem', async () => {
  const user = mount(<ResetPasswordPage />, '/start?token=signed')
  await user.type(screen.getByLabelText('Nova senha', { selector: 'input' }), 'Secret123')
  await user.type(screen.getByLabelText('Confirmar nova senha', { selector: 'input' }), 'Outra123')
  await user.click(screen.getByRole('button', { name: 'Salvar senha' }))
  expect(toast.error).toHaveBeenCalledWith('As senhas não conferem.')
  expect(authApi.confirmPasswordReset).not.toHaveBeenCalled()
})
it('redefinição envia token e nova senha e retorna ao login', async () => {
  vi.mocked(authApi.confirmPasswordReset).mockResolvedValue({ reset: true })
  const user = mount(<ResetPasswordPage />, '/start?token=signed')
  await user.type(screen.getByLabelText('Nova senha', { selector: 'input' }), 'Secret123')
  await user.type(screen.getByLabelText('Confirmar nova senha', { selector: 'input' }), 'Secret123')
  await user.click(screen.getByRole('button', { name: 'Salvar senha' }))
  expect(authApi.confirmPasswordReset).toHaveBeenCalledWith('signed', 'Secret123')
  expect(await screen.findByRole('heading', { name: '/login' })).toBeVisible()
})
it('token rejeitado mantém a tela e informa mensagem da API', async () => {
  vi.mocked(authApi.confirmPasswordReset).mockRejectedValue(new ApiError('Token expirado', 400, 'INVALID_TOKEN'))
  const user = mount(<ResetPasswordPage />, '/start?token=signed')
  await user.type(screen.getByLabelText('Nova senha', { selector: 'input' }), 'Secret123')
  await user.type(screen.getByLabelText('Confirmar nova senha', { selector: 'input' }), 'Secret123')
  await user.click(screen.getByRole('button', { name: 'Salvar senha' }))
  expect(toast.error).toHaveBeenCalledWith('Token expirado')
  expect(screen.queryByRole('heading', { name: '/login' })).toBeNull()
})
it.each([true, false])('verificação de e-mail apresenta resultado sucesso=%s', async success => {
  if (success) vi.mocked(authApi.verifyEmail).mockResolvedValue({ verified: true })
  else vi.mocked(authApi.verifyEmail).mockRejectedValue(new ApiError('Token expirado', 400, 'INVALID_TOKEN'))
  mount(<VerifyEmailPage />, '/start?token=signed')
  expect(await screen.findByText(success ? 'E-mail confirmado. Você já pode usar a conta.' : 'Token expirado')).toBeVisible()
  expect(authApi.verifyEmail).toHaveBeenCalledWith('signed')
})
it('verificação sem token não chama o backend', () => {
  mount(<VerifyEmailPage />)
  expect(screen.getByText('Link inválido.')).toBeVisible()
  expect(authApi.verifyEmail).not.toHaveBeenCalled()
})
it.each([
  [{ username: 'hero', has_usable_password: true }, '/panel', null],
  [{ username: 'oauth', has_usable_password: false }, '/complete-account', null],
  [{ linked: true }, '/panel/security', null],
  [{ requires_2fa: true, challenge: 'challenge' }, '/login', 'challenge'],
] as const)('callback OAuth respeita resultado %j', async (response, destination, challenge) => {
  vi.mocked(authApi.completeOAuth).mockResolvedValue(response as any)
  mount(<OAuthCallbackPage />, '/callback/google?code=code&state=state', '/callback/:provider')
  expect(await screen.findByRole('heading', { name: destination })).toBeVisible()
  expect(authApi.completeOAuth).toHaveBeenCalledOnce()
  expect(authApi.completeOAuth).toHaveBeenCalledWith('google', 'code', 'state')
  if (challenge) { expect(screen.getByRole('status')).toHaveTextContent(challenge); expect(refreshUser).not.toHaveBeenCalled() }
})
it.each([[true, 1], [false, 0], [undefined, 0]] as const)('callback OAuth com is_new_user=%s registra %s cadastro', async (isNew, times) => {
  vi.mocked(authApi.completeOAuth).mockResolvedValue({ username: 'oauth', has_usable_password: false, is_new_user: isNew } as never)
  mount(<OAuthCallbackPage />, '/callback/discord?code=novo&state=state', '/callback/:provider')
  expect(await screen.findByRole('heading', { name: '/complete-account' })).toBeVisible()
  expect(trackRegistration).toHaveBeenCalledTimes(times)
  if (times) expect(trackRegistration).toHaveBeenCalledWith('discord')
})
it.each(['/callback/unknown?code=c&state=s', '/callback/google?code=c', '/callback/discord?state=s'])('callback inválido %s não troca credenciais', async url => {
  mount(<OAuthCallbackPage />, url, '/callback/:provider')
  expect(await screen.findByRole('heading', { name: '/login' })).toBeVisible()
  expect(authApi.completeOAuth).not.toHaveBeenCalled()
})
it('erro do provedor retorna ao login', async () => {
  vi.mocked(authApi.completeOAuth).mockRejectedValue(new ApiError('Expirado', 400, 'OAUTH_STATE_INVALID'))
  mount(<OAuthCallbackPage />, '/callback/google?code=c&state=s', '/callback/:provider')
  expect(await screen.findByRole('heading', { name: '/login' })).toBeVisible()
  expect(toast.error).toHaveBeenCalledWith('Expirado')
})

it('callback em strict mode troca o código google uma única vez', async () => {
  vi.mocked(authApi.completeOAuth).mockResolvedValue({ username: 'hero', has_usable_password: true } as never)
  render(
    <StrictMode>
      <MemoryRouter initialEntries={['/callback/google?code=code&state=state']}>
        <Routes>
          <Route path="/callback/:provider" element={<OAuthCallbackPage />} />
          <Route path="*" element={<Location />} />
        </Routes>
      </MemoryRouter>
    </StrictMode>,
  )
  expect(await screen.findByRole('heading', { name: '/panel' })).toBeVisible()
  expect(authApi.completeOAuth).toHaveBeenCalledOnce()
  expect(authApi.completeOAuth).toHaveBeenCalledWith('google', 'code', 'state')
})

it.each(['OAUTH_STATE_INVALID', 'OAUTH_ACCOUNT_UNVERIFIED'])('callback rejeitado por segurança %s não restaura sessão', async code => {
  vi.mocked(authApi.completeOAuth).mockRejectedValue(new ApiError('Recupere o acesso para continuar.', 409, code))
  mount(<OAuthCallbackPage />, '/callback/google?code=c&state=s', '/callback/:provider')
  expect(await screen.findByRole('heading', { name: '/login' })).toBeVisible()
  expect(refreshUser).not.toHaveBeenCalled()
  expect(toast.error).toHaveBeenCalledWith('Recupere o acesso para continuar.')
})
it('verificação usa o token tirado da barra de endereço na inicialização', async () => {
  vi.mocked(authApi.verifyEmail).mockResolvedValue({ verified: true })
  window.history.replaceState(null, '', '/verify-email?token=limpo')
  try {
    scrubSensitiveQueryForCurrentPath()
    expect(window.location.href).not.toContain('limpo')
    mount(<VerifyEmailPage />)
    expect(await screen.findByText('E-mail confirmado. Você já pode usar a conta.')).toBeInTheDocument()
    expect(authApi.verifyEmail).toHaveBeenCalledWith('limpo')
  } finally {
    window.history.replaceState(null, '', '/')
  }
})
