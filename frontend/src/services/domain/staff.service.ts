import { request } from '../infra/http'
import type { ApiItemDelivery, ApiPaymentOrder, ApiStaffBanner } from '../types'
import { shopOfferBody, type ShopOfferImageInput } from './shopOfferBody'

export interface ApiInitialCharacterItem {
  item_id: number
  quantity: number
  enchant: number
  slot: number | null
}
export interface ApiCharacterStart {
  level: number
  xp: string
  sp: string
  title: string
  x: number
  y: number
  z: number
  items: ApiInitialCharacterItem[]
}
export interface ApiCharacterCreation {
  default: ApiCharacterStart
  classes: Record<string, ApiCharacterStart>
}

export interface ApiPanelSettings {
  unstuck_location?: { x: number; y: number; z: number } | null
  character_creation?: ApiCharacterCreation
  id: string | null
  slogan: string
  name: string
  description: string
  chronicle: string
  rates: Record<string, string>
  enchant: Record<string, string>
  max_level: number
  features: string[]
  notes: Record<string, string>
  coming_soon: boolean
  staff_only_login: boolean
  allow_registration: boolean
  allow_l2_registration: boolean
  coming_soon_show_info: boolean
  coming_soon_show_champions: boolean
  coming_soon_title: string
  coming_soon_subtitle: string
  coming_soon_at: string | null
  seo_title: string
  seo_description: string
  og_image: string
  discord_url: string
  whatsapp_url: string
  facebook_url: string
  instagram_url: string
  youtube_url: string
  trailer_youtube_id: string
  is_active: boolean
}

export interface ApiStaffService {
  code: string
  name: string
  price: string
  active: boolean
}

export interface ApiStaffCoin {
  id: string | null
  name: string
  coin_id: number
  multiplier: string
  usd_multiplier: string
  game_units_per_coin: string
  withdraw_fee_percent: string
  active: boolean
}

export interface ApiStaffWalletPromo {
  id: string | null
  percent: string
  title: string
  description: string
  badge: string
  stacking_mode: 'max' | 'sum'
  first_purchase_active: boolean
  first_purchase_percent: string
  pix_bonus_percent: string
  active: boolean
  starts_at: string | null
  ends_at: string | null
  currently_active: boolean
}

export interface ApiStaffBonusTier {
  id: string
  min_amount: number
  max_amount: number | null
  percent: string
  description: string
  active: boolean
  order: number
}

export interface ApiBonusSimulationResult {
  amount: string | number
  bonus?: string | number
  percent?: string
  total?: string | number
  description?: string
  tier_bonus?: string | number
  promo_bonus?: string | number
  pix_bonus?: string | number
  first_purchase_bonus?: string | number
  total_percent?: string
  bonus_coins?: string | number
  total_coins?: string | number
  rule_applied?: string
  payment_method?: string
  is_first_purchase?: boolean
  breakdown?: {
    tier_bonus: string | number
    promo_bonus: string | number
    pix_bonus: string | number
    first_purchase_bonus: string | number
  }
}


export interface ApiStaffChargeCurrency {
  id: string
  code: string
  symbol: string
  name: string
  coins_per_unit: string
  is_settlement: boolean
  enabled: boolean
  sort_order: number
}

export interface ApiStaffCoinPackage {
  id: string
  code: string
  name: string
  coins: string
  price_brl: string
  price_usd: string
  prices?: Record<string, string>
  badge: string
  active: boolean
  sort_order: number
}

export interface ApiStaffShopItem extends ApiItemDelivery {
  image_url?: string | null
  id: string
  name: string
  item_id: number
  price: string
  quantity: number
  active: boolean
}

export interface ApiStaffShopAutoconfig {
  created: { items: number; packages: number }
  items_total: number
  packages_total: number
}

export interface ApiStaffNews {
  id: string
  slug: string
  title: string
  title_en: string
  title_es: string
  excerpt: string
  excerpt_en: string
  excerpt_es: string
  body: string
  body_en: string
  body_es: string
  is_published: boolean
  published_at: string | null
}

export interface ApiStaffCalendarEvent {
  id: string
  title: string
  title_en: string
  title_es: string
  description: string
  description_en: string
  description_es: string
  starts_at: string | null
  ends_at: string | null
  color: string
  is_published: boolean
}

export interface ApiStaffFaq {
  id: string
  question: string
  short_answer: string
  answer: string
  question_en: string
  short_answer_en: string
  answer_en: string
  question_es: string
  short_answer_es: string
  answer_es: string
  category: string
  keywords: string
  keywords_en: string
  keywords_es: string
  audience: string
  assistant_only: boolean
  order: number
  is_published: boolean
}

export interface ApiStaffWikiPage {
  id: string
  slug: string
  title: string
  title_en: string
  title_es: string
  summary: string
  summary_en: string
  summary_es: string
  body: string
  body_en: string
  body_es: string
  category: string
  icon: string
  order: number
  is_published: boolean
  is_menu_item: boolean
}

export interface ApiStaffDownload {
  id: string
  title: string
  url: string
  category: string
  order: number
  is_published: boolean
}

export interface ApiStaffNotification {
  id: string
  user_id: string
  username: string
  title: string
  body: string
  kind: string
  link: string
  is_read: boolean
  created_at: string
  sent?: number
  broadcast?: boolean
}

export interface ApiStaffGame {
  id: string
  code: string
  name: string
  active: boolean
  settings: Record<string, unknown>
}

export interface ApiStaffGameAutoconfig {
  games: Array<{
    code: string
    name: string
    activated: boolean
    created: Record<string, number>
  }>
}

export interface ApiStaffGameAccount {
  login: string
  email: string
  linked: boolean
  linked_user_id: string | null
  panel_username: string | null
}

export interface ApiSecretsStatus {
  runtime_rotation_enabled: boolean
  restart_required: boolean
  auto_rotate_days: number
  fallback_ttl_days: number
  confirmation_domain: string
  action_count: number
  attention_count: number
  secrets: Array<{
    name: string
    fingerprint: string
    present: boolean
    level: 'ok' | 'attention' | 'action' | 'optional'
    fallback_count: number
    rotated_at: string | null
    stale_fallbacks: boolean
    notes: string[]
  }>
  pending_jobs: Array<Record<string, unknown>>
  recent_jobs: Array<Record<string, unknown>>
}

export interface ApiSecretActionResult {
  ok: boolean
  job_id: string | null
  status: string
  message: string
  restart_required: boolean
  details: Record<string, unknown>
}

export interface ApiIntegrationPixelToken {
  pixel_id: string
  configured: boolean
  fingerprint: string
  /** O mesmo token vale para todos os pixels. */
  shared: boolean
}

export interface ApiIntegrationField {
  key: string
  configured: boolean
  fingerprint: string
  value: string | number | boolean | null
  masked: string
  /** Só em META_CAPI_ACCESS_TOKEN: estado do token de cada pixel da Meta. */
  items?: ApiIntegrationPixelToken[] | null
}

export interface ApiIntegrationSection {
  section: string
  fields: ApiIntegrationField[]
  updated_at: string | null
}

export interface ApiIntegrationsStatus {
  revision: number
  payments: ApiIntegrationSection
  lineage: ApiIntegrationSection
  smtp: ApiIntegrationSection
  oauth: ApiIntegrationSection
  denkynho: ApiIntegrationSection
  storage: ApiIntegrationSection
  observability: ApiIntegrationSection
  analytics: ApiIntegrationSection
}

export interface ApiIntegrationProbeResult {
  ok: boolean
  message: string
  details: Record<string, unknown>
}

export interface ApiAuditLogEntry {
  id: number
  actor_id: number | null
  actor_username: string
  action: string
  request_id: string
  ip_address: string | null
  method: string
  path: string
  status_code: number
  target_type: string
  target_id: string
  payload: Record<string, unknown>
  created_at: string
}

export interface ApiAuditLogPage {
  count: number
  total_pages: number
  results: ApiAuditLogEntry[]
}

export interface ApiAuditLogFilters {
  actor?: string
  action?: string
  method?: string
  status_min?: number
  status_max?: number
  date_from?: string
  date_to?: string
  search?: string
  page?: number
  page_size?: number
}

export interface ApiMetricSeries {
  label: string
  value: number
}

export interface ApiRecentAuditEntry {
  actor_username: string
  action: string
  status_code: number
  created_at: string
}

export interface ApiMetricsDashboard {
  registrations_today: number
  logins_today: number
  revenue_today_brl: number
  active_users_24h: number
  total_users: number
  total_orders: number
  pending_orders: number
  failed_webhooks_24h: number
  audit_events_24h: number
  registrations_series: ApiMetricSeries[]
  revenue_series: ApiMetricSeries[]
  recent_audit: ApiRecentAuditEntry[]
  top_actions: ApiMetricSeries[]
}

export type IntegrationSectionId =
  | 'payments'
  | 'lineage'
  | 'smtp'
  | 'oauth'
  | 'analytics'
  | 'denkynho'
  | 'storage'
  | 'observability'

export const staffApi = {
  panel: () => request<ApiPanelSettings>('/staff/panel/'),
  savePanel: (payload: Partial<ApiPanelSettings>) =>
    request<ApiPanelSettings>('/staff/panel/', { method: 'PUT', body: JSON.stringify(payload) }),
  services: () => request<ApiStaffService[]>('/staff/services/'),
  saveServices: (items: ApiStaffService[]) =>
    request<ApiStaffService[]>('/staff/services/', { method: 'PUT', body: JSON.stringify(items) }),
  coins: () => request<ApiStaffCoin>('/staff/coins/'),
  saveCoins: (payload: Partial<ApiStaffCoin>) =>
    request<ApiStaffCoin>('/staff/coins/', { method: 'PUT', body: JSON.stringify(payload) }),
  walletPromo: () => request<ApiStaffWalletPromo>('/staff/wallet-promo/'),
  saveWalletPromo: (payload: Partial<ApiStaffWalletPromo>) =>
    request<ApiStaffWalletPromo>('/staff/wallet-promo/', { method: 'PUT', body: JSON.stringify(payload) }),
  bonusTiers: () => request<ApiStaffBonusTier[]>('/staff/bonus-tiers/'),
  saveBonusTier: (payload: Partial<ApiStaffBonusTier>) =>
    request<ApiStaffBonusTier>('/staff/bonus-tiers/', {
      method: payload.id ? 'PUT' : 'POST',
      body: JSON.stringify(payload),
    }),
  deleteBonusTier: (id: string) =>
    request<{ deleted: boolean }>('/staff/bonus-tiers/', { method: 'DELETE', body: JSON.stringify({ id }) }),
  previewBonusSimulation: (payload: { amount: number; payment_method?: string; is_first_purchase?: boolean }) =>
    request<ApiBonusSimulationResult>('/staff/bonus-simulation/', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  coinPackages: () => request<ApiStaffCoinPackage[]>('/staff/coin-packages/'),
  saveCoinPackage: (payload: Partial<ApiStaffCoinPackage>) =>
    request<ApiStaffCoinPackage>('/staff/coin-packages/', {
      method: payload.id ? 'PUT' : 'POST',
      body: JSON.stringify(payload),
    }),
  deleteCoinPackage: (id: string) =>
    request<{ deleted: boolean }>('/staff/coin-packages/', { method: 'DELETE', body: JSON.stringify({ id }) }),
  chargeCurrencies: () => request<ApiStaffChargeCurrency[]>('/staff/charge-currencies/'),
  saveChargeCurrency: (payload: Partial<ApiStaffChargeCurrency>) =>
    request<ApiStaffChargeCurrency>('/staff/charge-currencies/', {
      method: payload.id ? 'PUT' : 'POST',
      body: JSON.stringify(payload),
    }),
  deleteChargeCurrency: (id: string) =>
    request<{ deleted: boolean }>('/staff/charge-currencies/', {
      method: 'DELETE',
      body: JSON.stringify({ id }),
    }),
  deleteShopItem: (id: string) => request<{ deleted: boolean }>('/staff/shop/', { method: 'DELETE', body: JSON.stringify({ id }) }),
  shop: () => request<ApiStaffShopItem[]>('/staff/shop/'),
  saveShopItem: (payload: Partial<ApiStaffShopItem> & ShopOfferImageInput) =>
    request<ApiStaffShopItem>('/staff/shop/', {
      method: payload.id ? 'PUT' : 'POST',
      body: shopOfferBody(payload),
    }),
  autoconfigShop: () =>
    request<ApiStaffShopAutoconfig>('/staff/shop/autoconfig/', { method: 'POST', body: JSON.stringify({}) }),
  deleteNews: (id: string) => request<{ deleted: boolean }>('/staff/news/', { method: 'DELETE', body: JSON.stringify({ id }) }),
  news: () => request<ApiStaffNews[]>('/staff/news/'),
  saveNews: (payload: Partial<ApiStaffNews>) =>
    request<ApiStaffNews>('/staff/news/', {
      method: payload.id ? 'PUT' : 'POST',
      body: JSON.stringify(payload),
    }),
  calendar: () => request<ApiStaffCalendarEvent[]>('/staff/calendar/'),
  saveCalendar: (payload: Partial<ApiStaffCalendarEvent>) =>
    request<ApiStaffCalendarEvent>('/staff/calendar/', {
      method: payload.id ? 'PUT' : 'POST',
      body: JSON.stringify(payload),
    }),
  deleteCalendar: (id: string) =>
    request<{ deleted: boolean }>('/staff/calendar/', { method: 'DELETE', body: JSON.stringify({ id }) }),
  faq: () => request<ApiStaffFaq[]>('/staff/faq/'),
  saveFaq: (payload: Partial<ApiStaffFaq>) =>
    request<ApiStaffFaq>('/staff/faq/', {
      method: payload.id ? 'PUT' : 'POST',
      body: JSON.stringify(payload),
    }),
  deleteFaq: (id: string) =>
    request<{ deleted: boolean }>('/staff/faq/', { method: 'DELETE', body: JSON.stringify({ id }) }),
  wiki: () => request<ApiStaffWikiPage[]>('/staff/wiki/'),
  saveWiki: (payload: Partial<ApiStaffWikiPage>) =>
    request<ApiStaffWikiPage>('/staff/wiki/', {
      method: payload.id ? 'PUT' : 'POST',
      body: JSON.stringify(payload),
    }),
  deleteWiki: (id: string) =>
    request<{ deleted: boolean }>('/staff/wiki/', { method: 'DELETE', body: JSON.stringify({ id }) }),
  downloads: () => request<ApiStaffDownload[]>('/staff/downloads/'),
  saveDownload: (payload: Partial<ApiStaffDownload>) =>
    request<ApiStaffDownload>('/staff/downloads/', {
      method: payload.id ? 'PUT' : 'POST',
      body: JSON.stringify(payload),
    }),
  deleteDownload: (id: string) =>
    request<{ deleted: boolean }>('/staff/downloads/', { method: 'DELETE', body: JSON.stringify({ id }) }),
  notifications: (q?: string) =>
    request<ApiStaffNotification[]>(q ? `/staff/notifications/?q=${encodeURIComponent(q)}` : '/staff/notifications/'),
  sendNotification: (payload: { title: string; body?: string; kind?: string; link?: string; username?: string; broadcast?: boolean }) =>
    request<ApiStaffNotification>('/staff/notifications/', { method: 'POST', body: JSON.stringify(payload) }),
  deleteNotification: (id: string) =>
    request<{ deleted: boolean }>('/staff/notifications/', { method: 'DELETE', body: JSON.stringify({ id }) }),
  deleteGame: (id: string) => request<{ deleted: boolean }>('/staff/games/', { method: 'DELETE', body: JSON.stringify({ id }) }),
  games: () => request<ApiStaffGame[]>('/staff/games/'),
  saveGame: (payload: Partial<ApiStaffGame>) =>
    request<ApiStaffGame>('/staff/games/', { method: 'PUT', body: JSON.stringify(payload) }),
  autoconfigGames: (code?: string) =>
    request<ApiStaffGameAutoconfig>('/staff/games/autoconfig/', {
      method: 'POST',
      body: JSON.stringify(code ? { code } : {}),
    }),
  inspectAccount: (login: string) =>
    request<ApiStaffGameAccount>(`/staff/accounts/?login=${encodeURIComponent(login)}`),
  unlinkAccount: (login: string) =>
    request<ApiStaffGameAccount>('/staff/accounts/unlink/', {
      method: 'POST',
      body: JSON.stringify({ login }),
    }),
  confirmMockPayment: (orderId: string) =>
    request<ApiPaymentOrder>(`/staff/payments/${orderId}/confirm-mock/`, { method: 'POST' }),
  secretsStatus: () => request<ApiSecretsStatus>('/staff/secrets/'),
  secretsAction: (payload: { kind: string; confirmation: string; apply_now?: boolean }) =>
    request<ApiSecretActionResult>('/staff/secrets/actions/', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  secretsApplyJob: (jobId: string) =>
    request<ApiSecretActionResult>(`/staff/secrets/jobs/${jobId}/apply/`, { method: 'POST' }),
  integrationsStatus: () => request<ApiIntegrationsStatus>('/staff/integrations/'),
  saveIntegrationSection: (section: IntegrationSectionId, payload: Record<string, unknown>) =>
    request<ApiIntegrationsStatus>(`/staff/integrations/${section}/`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    }),
  testIntegrationSection: (section: IntegrationSectionId, payload?: { to_email?: string }) =>
    request<ApiIntegrationProbeResult>(`/staff/integrations/${section}/test/`, {
      method: 'POST',
      body: JSON.stringify(payload || {}),
    }),
  banners: () => request<ApiStaffBanner[]>('/staff/banners/'),
  saveBanner: (payload: Partial<ApiStaffBanner> | FormData) => {
    if (payload instanceof FormData) {
      const id = payload.get('id') as string | null
      return request<ApiStaffBanner>('/staff/banners/', {
        method: id ? 'PUT' : 'POST',
        body: payload,
      })
    }
    return request<ApiStaffBanner>('/staff/banners/', {
      method: payload.id ? 'PUT' : 'POST',
      body: JSON.stringify(payload),
    })
  },
  deleteBanner: (id: string) =>
    request<{ deleted: boolean }>('/staff/banners/', { method: 'DELETE', body: JSON.stringify({ id }) }),
  auditLogs: (params?: ApiAuditLogFilters) => {
    const qs = params
      ? '?' + Object.entries(params)
          .filter(([, v]) => v !== undefined && v !== '')
          .map(([k, v]) => `${encodeURIComponent(k)}=${encodeURIComponent(String(v))}`)
          .join('&')
      : ''
    return request<ApiAuditLogPage>(`/staff/audit-logs/${qs}`)
  },
  metricsDashboard: () => request<ApiMetricsDashboard>('/staff/metrics/dashboard/'),
}
