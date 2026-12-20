import type { ApiGameSkill, ApiItemModifiers } from './domain/lineage.service'

export interface ApiUser {
  id: string
  username: string
  email: string
  first_name?: string
  last_name?: string
  display_name: string
  bio: string
  role: string
  roles?: string[]
  capabilities?: string[]
  is_email_verified: boolean
  fichas: number
  avatar_url: string | null
  is_2fa_enabled?: boolean
  is_staff?: boolean
  is_superuser?: boolean
  is_staff_member?: boolean
  has_usable_password?: boolean
  terms_accepted_at?: string | null
  terms_and_privacy_version?: string
  current_legal_docs_version?: string
  needs_terms_acceptance?: boolean
}

export interface ApiServerInfo {
  coin_name?: string
  name: string
  slogan: string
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
  seo_title?: string
  seo_description?: string
  og_title?: string
  og_description?: string
  og_image?: string
  discord_url?: string
  whatsapp_url?: string
  facebook_url?: string
  instagram_url?: string
  youtube_url?: string
  trailer_youtube_id?: string
  gtag_id?: string
  google_ads_id?: string
  google_ads_conversion_label?: string
  gtm_id?: string
  meta_pixel_id?: string
  tiktok_pixel_id?: string
  site_name_customized?: boolean
  site_description_customized?: boolean
}

export interface ApiServerStatus {
  game_online: boolean
  login_online: boolean
  players_online: number
}

export interface ApiRankingEntry {
  position: number
  name: string
  value: number
  extra?: Record<string, string | number | boolean | null>
}

export interface ApiWallet {
  coin_name?: string
  display_name?: string
  id: string
  balance: string
  bonus_balance: string
  /** Falso quando a equipe desativou a transferência entre jogadores. */
  transfer_enabled?: boolean
}

export interface ApiItemDelivery {
  enchant?: number
  modifiers?: Partial<ApiItemModifiers>
}

export interface ApiShopItem extends ApiItemDelivery {
  id: string
  name: string
  item_id: number
  price: string
  quantity: number
  image_url?: string | null
}

export interface ApiCartItem {
  id: string
  shop_item_id: string
  item_id: number
  name: string
  unit_price: string
  quantity: number
  grant_quantity: number
  line_total: string
}

export interface ApiCart {
  items: ApiCartItem[]
  count: number
  total: string
}

export interface ApiNews {
  id: string
  slug: string
  title: string
  excerpt: string
  body: string
  published_at: string
}

export interface ApiPaymentOrder {
  id: string
  amount: string
  coins: string
  currency: string
  package_code: string
  method: string
  status: string
  checkout_url: string
  client_secret?: string
  bonus_applied: string
  total_credited: string
  created_at?: string | null
  paid_at?: string | null
  pix_qr_code?: string
  pix_qr_code_base64?: string
  pix_ticket_url?: string
  boleto_url?: string
  boleto_barcode?: string
  gateway_message?: string
}

export interface ApiWalletTransaction {
  id: string
  kind: string
  amount: string
  description: string
  origin: string
  destination: string
  created_at: string
}

export interface ApiPage<T> {
  count: number
  total_pages: number
  next: string | null
  previous: string | null
  results: T[]
}

export interface ApiCoinPackage {
  id: string
  code: string
  name: string
  coins: string
  price_brl: string
  price_usd: string
  prices?: Record<string, string>
  badge: string
  bonus: string
  total_coins: string
}

export interface ApiChargeCurrencyCatalogItem {
  code: string
  symbol: string
  name: string
  coins_per_unit: string
  is_settlement: boolean
}

export interface ApiWalletPromo {
  percent: string
  title: string
  description: string
}

export interface ApiPaymentCatalog {
  currency: string
  currencies?: ApiChargeCurrencyCatalogItem[]
  methods: Array<{
    id: string
    public_key: string
    currencies: string[]
    retry_currencies?: string[]
    checkout_mode?: 'embedded' | 'redirect'
    auto_confirm?: boolean
    options?: {
      pix?: boolean
      boleto?: boolean
      credit_card?: boolean
      debit_card?: boolean
    }
  }>
  packages: ApiCoinPackage[]
  allow_custom_amount: boolean
  /** Limites do valor personalizado em moedas do site; 0 = sem limite. */
  custom_amount?: { enabled: boolean; min_coins: number; max_coins: number }
  promo: ApiWalletPromo | null
  /** Prioridade de método para BRL quando ambos os gateways estão ativos. */
  brl_method_priority?: 'user_choice' | 'mercadopago' | 'stripe'
}

export interface ApiBonusPreview {
  amount: string
  currency?: string
  coins?: string
  bonus: string
  percent: string
  description: string
  total: string
}

export interface ApiCharacterListing {
  id: string
  seller_username: string
  char_id: number
  char_name: string
  char_level: number
  char_class: number
  char_title: string
  char_sex: number
  char_pvp: number
  char_pk: number
  char_clan_name: string
  char_is_clan_leader: boolean
  equipment: Array<{
    item_id: number
    name: string
    quantity: number
    enchant: number
    slot: number | null
  }>
  bag_items?: Array<{
    item_id: number
    name?: string | null
    quantity?: number
    enchant?: number
    location?: string | null
    tradeable?: boolean | null
  }>
  skills?: ApiGameSkill[]
  price: string
  status: string
  notes: string
  created_at: string
  updated_at: string
  sold_at: string | null
}

export interface ApiAuthCapabilities {
  passkeys: boolean
  two_factor: boolean
  email_verification: boolean
  captcha: boolean
  hcaptcha_site_key: string
  google: boolean
  discord: boolean
  connected_providers: Array<'google' | 'discord'>
}

export interface ApiPasskeyCredential {
  id: string
  nickname: string
  created_at: string
  last_used_at: string | null
}

export interface ApiAuthSession {
  id: string
  created_at: string | null
  expires_at: string
  current: boolean
}

export interface ApiPasskeyBegin {
  options: Record<string, any>
  state: string
}

export interface ApiNotification {
  id: string
  title: string
  body: string
  kind: string
  link: string
  is_read: boolean
  created_at: string
}

export interface ApiNotificationList {
  unread: number
  results: ApiNotification[]
}

export interface ApiRoulettePrize {
  id: string
  name: string
  weight: number
  rarity: string
  item_id?: number
  quantity?: number
  enchant?: number
}

export interface ApiRouletteState {
  fichas: number
  fail_chance: number
  cost: number
  prizes: ApiRoulettePrize[]
}

export interface ApiSpinResult {
  failed: boolean
  fichas: number
  prize: { name: string; rarity: string; enchant: number; quantity?: number; item_id?: number } | null
}

export interface ApiDailyBonus {
  claimed?: boolean
  amount: string
  claimed_on?: string
  active?: boolean
}

export interface ApiBagItem extends ApiItemDelivery {
  item_id: number
  item_name: string
  quantity: number
  enchant: number
}

export interface ApiGamerProfile {
  xp: number
  level: number
  xp_next: number
  unlocked_now: string[]
  unlocked_count: number
  total_achievements: number
  achievements: Array<{ code: string; name: string; description: string; unlocked: boolean }>
  rewards: Array<{
    id: string
    kind: string
    reference: string
    description: string
    item_id?: number
    item_name: string
    quantity: number
    claimed: boolean
    available: boolean
  }>
}

export interface ApiBattlePass {
  season: { id: string; name: string; premium_price: string; ends_at: string } | null
  xp: number
  has_premium: boolean
  current_level: number
  levels: Array<{
    level: number
    required_xp: number
    unlocked: boolean
    rewards: Array<{
      id: string
      is_premium: boolean
      item_id?: number
      item_name: string
      quantity: number
      description: string
      claimed: boolean
      locked_premium: boolean
    }>
  }>
}

export interface ApiFishingState {
  fichas: number
  baits: number
  cost: number
  baits_per_token: number
  active: boolean
  rod: { level: number; xp: number }
  fish: Array<{ id: string; name: string; art?: string; rarity: string; min_rod_level: number }>
  recent: Array<{ success: boolean; fish: string | null; fish_art?: string | null; created_at: string }>
}

export interface ApiArenaHit {
  damage: number
  crit: boolean
}

export interface ApiBossDuel {
  monster_id: string
  player_hp: number
  player_max_hp: number
  boss_hp: number
  boss_max_hp: number
  round: number
  player_crits: number
  boss_crits: number
  player_damage: number
  boss_damage: number
}

export interface ApiFightResult {
  won: boolean | null
  phase?: 'start' | 'resume' | 'round' | 'win' | 'loss'
  rounds: number
  fragments_earned: number
  prize?: { item_id: number; item_name: string; quantity: number } | null
  run?: {
    weapon_level: number
    fragments: number
    rounds: number
    boss_name: string
    player_crits?: number
    boss_crits?: number
    player_damage?: number
    boss_damage?: number
  } | null
  weapon: { level: number; fragments: number }
  fichas: number
  duel?: ApiBossDuel | null
  last?: { player: ApiArenaHit; boss: ApiArenaHit | null } | null
}

export interface ApiEconomyState {
  fichas: number
  weapon: { level: number; fragments: number }
  monsters: Array<{
    id: string
    name: string
    level: number
    required_weapon_level: number
    fragment_reward: number
    is_boss?: boolean
    alive: boolean
    respawn_in: number
  }>
  duel?: ApiBossDuel | null
}

export interface ApiAuction {
  id: string
  seller_id: string
  seller_username: string
  kind: 'item' | 'character'
  item_id: number | null
  item_name: string
  item_enchant: number
  quantity: number
  min_bid: string
  current_bid: string | null
  highest_bidder_id: string | null
  highest_bidder_username: string | null
  character_name: string
  ends_at: string
  status: string
  created_at: string
  updated_at: string
  char_id?: number | null
  char_name?: string
  char_level?: number
  char_class?: number
  char_title?: string
  char_sex?: number
  char_pvp?: number
  char_pk?: number
  char_clan_name?: string
  char_is_clan_leader?: boolean
  equipment?: Array<{
    item_id: number
    name?: string | null
    quantity?: number
    enchant?: number
    slot?: number | null
  }>
  bag_items?: Array<{
    item_id: number
    name?: string | null
    quantity?: number
    enchant?: number
    location?: string | null
    tradeable?: boolean | null
  }>
  skills?: ApiGameSkill[]
  old_account?: string
}

export interface ApiSupportMessage {
  id: string
  body: string
  author_name: string
  is_staff_reply: boolean
  is_internal: boolean
  created_at: string
}

export interface ApiSupportTicket {
  id: string
  protocol: string
  subject: string
  description: string
  category: string
  category_label: string
  priority: string
  priority_label: string
  status: string
  status_label: string
  context: Record<string, string>
  assigned_to: string | null
  created_at: string
  updated_at: string
  last_activity_at: string
  first_response_at: string | null
  resolved_at: string | null
  closed_at: string | null
  sla_due_at: string
  sla_breached: boolean
  message_count?: number
  messages?: ApiSupportMessage[]
  customer?: { id: string; username: string; display_name: string; email: string }
}

export interface ApiSupportList {
  results: ApiSupportTicket[]
  summary: Record<string, number>
}

export interface ApiBanner {
  id: string
  title: string
  badge: string
  description: string
  image?: string
  image_url?: string
  link: string
  link_text: string
  secondary_link: string
  secondary_link_text: string
  display_type: 'normal' | 'popup'
  target_location: 'landing' | 'coming_soon' | 'landing_and_coming_soon' | 'panel' | 'all'
  dismiss_policy: 'session' | 'always' | 'days' | 'dismiss_forever'
  dismiss_days: number
  auto_close: boolean
  auto_close_delay: number
  show_close_button: boolean
  width?: number
  width_px?: number
  height?: number
  order: number
}

export interface ApiStaffBanner {
  id?: string
  title: string
  title_en: string
  title_es: string
  badge: string
  badge_en?: string
  badge_es?: string
  description: string
  description_en: string
  description_es: string
  image?: string
  image_url?: string
  link: string
  link_text: string
  link_text_en: string
  link_text_es: string
  secondary_link: string
  secondary_link_text: string
  secondary_link_text_en: string
  secondary_link_text_es: string
  display_type: 'normal' | 'popup'
  target_location: 'landing' | 'coming_soon' | 'landing_and_coming_soon' | 'panel' | 'all'
  dismiss_policy: 'session' | 'always' | 'days' | 'dismiss_forever'
  dismiss_days: number
  auto_close: boolean
  auto_close_delay: number
  show_close_button: boolean
  width?: number
  width_px?: number
  height?: number
  is_active: boolean
  order: number
  start_date?: string | null
  end_date?: string | null
  created_at?: string
  updated_at?: string
}

/** Estado de delegação restrita, com revisão para evitar sobrescrever alterações concorrentes. */
export type ApiUserAccess = {
  id: string; username: string; role: string; additional_roles: string[];
  is_staff: boolean; is_superuser: boolean; capabilities: string[];
  extra_capabilities: string[]; explicit_permissions: string[]; other_groups: string[]; revision: string;
}
export type ApiAccessUpdate = Pick<ApiUserAccess, 'role' | 'additional_roles' | 'is_staff' | 'revision'>
