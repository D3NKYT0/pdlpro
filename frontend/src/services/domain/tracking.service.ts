import { request } from '../infra/http'
import type { AttributionTouch } from '../../lib/attribution'
import type { MetaServerEvent } from '../../lib/tracking'

export type TrackMetaEventResult = { queued: boolean; reason: string; event_id: string }

export type MarketingStatePayload = {
  marketing_consent: boolean
  fbp?: string
  fbc?: string
  fbclid?: string
  event_source_url?: string
  first_touch?: AttributionTouch | null
  last_touch?: AttributionTouch | null
}

export type MarketingState = {
  marketing_consent: boolean
  first_touch: AttributionTouch | null
  last_touch: AttributionTouch | null
}

/** Conversions API (Meta) e atribuição da conta. O token da Meta fica só no servidor. */
export const trackingApi = {
  /** Repete pelo servidor um evento do Pixel; `keepalive` sobrevive à troca de página. */
  sendMetaEvent: (event: MetaServerEvent) =>
    request<TrackMetaEventResult>('/public/tracking/meta/events/', {
      method: 'POST',
      body: JSON.stringify(event),
      keepalive: true,
    }),
  /** Consentimento de marketing, cookies do Pixel e origem (UTMs) do jogador logado. */
  syncState: (payload: MarketingStatePayload) =>
    request<MarketingState>('/customer/tracking/state/', { method: 'POST', body: JSON.stringify(payload) }),
}
