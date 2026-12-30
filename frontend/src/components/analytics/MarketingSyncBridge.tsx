import { useEffect, useRef } from 'react'
import { useAuth } from '../../contexts/AuthContext'
import { useCookieConsent } from '../../contexts/CookieConsentContext'
import {
  attributionSignature,
  captureAttribution,
  forgetPersistentAttribution,
  readAttribution,
} from '../../lib/attribution'
import { hasAnalyticsConsent, hasMarketingConsent } from '../../lib/cookieConsent'
import { forgetEngagementVisit } from '../../lib/engagement'
import { metaBrowserSignals, setMetaServerRelay } from '../../lib/tracking'
import { trackingApi } from '../../services/api'

/**
 * Liga o rastreamento do navegador ao backend:
 * - injeta o envio dos eventos Meta à Conversions API (`/public/tracking/meta/events/`);
 * - com sessão, sincroniza consentimento de marketing, cookies do Pixel e origem (UTMs) da conta.
 *
 * Revogar o consentimento avisa o servidor, que apaga os sinais guardados. Falhas de rede são
 * ignoradas: o rastreamento nunca interrompe a navegação.
 */
export function MarketingSyncBridge() {
  const { user } = useAuth()
  const { consent, hasDecided } = useCookieConsent()
  const lastSync = useRef<string | null>(null)

  useEffect(() => {
    setMetaServerRelay((event) => {
      void trackingApi.sendMetaEvent(event).catch(() => undefined)
    })
    return () => setMetaServerRelay(null)
  }, [])

  useEffect(() => {
    const allowMarketing = hasDecided && hasMarketingConsent(consent)
    const allowAttribution = hasDecided && (allowMarketing || hasAnalyticsConsent(consent))
    // Com consentimento, a origem guardada só na sessão passa a valer entre visitas.
    const attribution = allowAttribution ? captureAttribution() : readAttribution()
    if (hasDecided && !allowAttribution) forgetPersistentAttribution()
    // O dia da última visita (ReturningVisitor) só fica guardado com consentimento de marketing.
    if (hasDecided && !allowMarketing) forgetEngagementVisit()
    if (!user?.id || !hasDecided) return

    const signature = [user.id, allowMarketing, allowAttribution ? attributionSignature(attribution) : ''].join('|')
    if (lastSync.current === signature) return
    lastSync.current = signature

    const signals = allowMarketing ? metaBrowserSignals() : {}
    void trackingApi
      .syncState({
        marketing_consent: allowMarketing,
        ...signals,
        first_touch: allowAttribution ? attribution.first : null,
        last_touch: allowAttribution ? attribution.last : null,
      })
      .catch(() => {
        lastSync.current = null
      })
  }, [user?.id, consent, hasDecided])

  return null
}
