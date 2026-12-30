import { apiErrorMessage } from '../lib/errors'
import { useEffect, useRef } from 'react'
import { useTranslation } from 'react-i18next'
import { useNavigate, useParams } from 'react-router-dom'
import toast from 'react-hot-toast'
import { AuthPanel } from '../components/auth/AuthPanel'
import { useAuth } from '../contexts/AuthContext'
import type { OAuthProvider } from '../lib/oauth'
import { trackRegistration } from '../lib/tracking'
import { useSensitiveParam } from '../hooks/useSensitiveParam'
import { authApi, isTwoFactorChallenge } from '../services/api'

const oauthCompletions = new Map<string, Promise<void>>()

function completeOAuthOnce(key: string, run: () => Promise<void>) {
  const current = oauthCompletions.get(key)
  if (current) return current
  const pending = run().finally(() => {
    if (oauthCompletions.get(key) === pending) oauthCompletions.delete(key)
  })
  oauthCompletions.set(key, pending)
  return pending
}

export function OAuthCallbackPage() {
  const { t } = useTranslation('auth')
  const { provider } = useParams()
  const code = useSensitiveParam('code')
  const state = useSensitiveParam('state')
  const navigate = useNavigate()
  const { refreshUser } = useAuth()
  const started = useRef(false)

  useEffect(() => {
    if (started.current) return
    started.current = true
    if ((provider !== 'google' && provider !== 'discord') || !code || !state) {
      toast.error(t('oauth.invalidResponse'))
      navigate('/login', { replace: true })
      return
    }

    const key = `${provider}:${code}:${state}`
    void completeOAuthOnce(key, () => authApi.completeOAuth(provider as OAuthProvider, code, state).then(async (result) => {
      if ('linked' in result && result.linked) {
        toast.success(t('oauth.linkedSuccess'))
        navigate('/panel/security', { replace: true })
        return
      }
      if (isTwoFactorChallenge(result)) {
        navigate('/login', { replace: true, state: { oauthChallenge: result.challenge } })
        return
      }
      await refreshUser()
      if ('is_new_user' in result && result.is_new_user) trackRegistration(provider)
      toast.success(t('oauth.loginSuccess', { provider: provider === 'google' ? t('common.google') : t('common.discord') }))
      navigate(
        'has_usable_password' in result && result.has_usable_password === false
          ? '/complete-account'
          : '/panel',
        { replace: true },
      )
    }).catch((error) => {
      toast.error(apiErrorMessage(error, t('oauth.error')))
      navigate('/login', { replace: true })
    }))
  }, [code, navigate, provider, refreshUser, state, t])

  return (
    <AuthPanel title={t('oauth.title')} lead={t('oauth.lead')}>
      <div className="auth-oauth-loading">
        <span className="spinner" /> {t('oauth.authenticating')}
      </div>
    </AuthPanel>
  )
}
