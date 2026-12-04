import { request } from '../infra/http'

export interface ApiGameAccount {
  login: string
  email: string
  linked_user_id: string | null
}

export interface ApiAccessibleAccount {
  login: string
  is_primary: boolean
  linked: boolean
}

export type ApiPrimaryLoginStatus = 'available' | 'owned' | 'unclaimed' | 'taken'

export interface ApiPrimaryLoginState {
  login: string
  status: ApiPrimaryLoginStatus
}

export interface ApiGameCharacter {
  race?: string | null
  char_id: number
  name: string
  level: number
  online: boolean
  sex: number
  pvp: number
  pk: number
  class_id: number
  title: string
  clan_name: string
  is_clan_leader: boolean
  karma: number
  adena: number
  online_time: number
  last_access: number
  clan_id: number
  ally_id: number
  ally_name: string
  clan_crest_base64: string
  ally_crest_base64: string
  hair_style?: number
  hair_color?: number
  face?: number
}

export interface ApiServiceTown {
  id: string
  x: number
  y: number
  z: number
}

export interface ApiServicePrices {
  CHANGE_NICKNAME: string
  CHANGE_SEX: string
  LINK_SLOT: string
  UNSTUCK: string
  TELEPORT?: string
  APPEARANCE?: string
  CLEAR_KARMA?: string
  CLEAR_PK?: string
  available?: string[]
  catalog?: {
    towns: ApiServiceTown[]
    chronicle?: 'interlude' | 'high_five'
    delivery_modifier_fields?: (keyof ApiItemModifiers)[]
    character_creation_available?: boolean
    appearance: {
      hair_style_max_male: number
      hair_style_max_female: number
      hair_color_max: number
      face_max: number
    }
  }
}

export function serviceAvailable(prices: ApiServicePrices | undefined, code: string) {
  if (!prices) return false
  if (prices.available) return prices.available.includes(code)
  return code in prices
}

export interface ApiItemModifiers {
  augment_option_1: number
  augment_option_2: number
  element_fire: number
  element_water: number
  element_wind: number
  element_earth: number
  element_holy: number
  element_dark: number
}

export interface ApiInventoryRow {
  inventory_id: string
  character_name: string
  account_name: string
  character: ApiGameCharacter
  items: Array<{
    id: string
    inventory_id: string
    item_id: number
    item_name: string
    quantity: number
    enchant: number
    modifiers?: ApiItemModifiers
  }>
}

export interface ApiGameItem {
  item_id: number
  name: string
  quantity: number
  enchant: number
  tradeable: boolean
  location?: string | null
  modifiers?: ApiItemModifiers
}

export type SkillOperate = 'active' | 'passive' | 'toggle'
export type SkillKind = 'attack' | 'defense' | 'buff' | 'debuff' | 'heal' | 'summon' | 'utility'
export type SkillGroup = 'physical' | 'magic' | 'reinforcement' | 'weaken' | 'special' | 'other'

export interface ApiGameSkill {
  skill_id: number
  name: string
  level: number
  class_index: number
  class_id?: number | null
  icon_url: string
  operate: SkillOperate
  kind: SkillKind
  group: SkillGroup
  skill_type: string
  enchant: number
  enchant_route: number
  enchant_max: number
  enchantable: boolean
}

export interface ApiCharacterEquipmentItem extends ApiGameItem {
  slot: number
}

export const lineageApi = {
  accounts: () =>
    request<{
      accounts: ApiAccessibleAccount[]
      slots: { used: number; total: number; can_link: boolean }
      primary: ApiPrimaryLoginState
    }>('/customer/server/accounts/'),
  register: (password: string, login?: string) =>
    request<ApiGameAccount>('/customer/server/accounts/register/', {
      method: 'POST',
      body: JSON.stringify({ password, ...(login ? { login } : {}) }),
    }),
  setActiveAccount: (login: string) =>
    request<{ ok: boolean; active_login: string }>('/customer/server/accounts/active/', {
      method: 'POST',
      body: JSON.stringify({ login }),
    }),
  link: (login: string, password: string) =>
    request<ApiGameAccount>('/customer/server/accounts/link/', {
      method: 'POST',
      body: JSON.stringify({ login, password }),
    }),
  requestLinkByEmail: (email: string) =>
    request<{ sent: boolean }>('/customer/server/accounts/link-email/', {
      method: 'POST',
      body: JSON.stringify({ email }),
    }),
  confirmLinkByEmail: (token: string) =>
    request<ApiGameAccount>('/customer/server/accounts/link-email/confirm/', {
      method: 'POST',
      body: JSON.stringify({ token }),
    }),
  unlink: (login: string) =>
    request('/customer/server/accounts/unlink/', { method: 'POST', body: JSON.stringify({ login }) }),
  changePassword: (login: string, password: string) =>
    request<{ ok: boolean }>('/customer/server/accounts/password/', {
      method: 'POST',
      body: JSON.stringify({ login, password }),
    }),
  characters: (login?: string) =>
    request<ApiGameCharacter[]>(`/customer/server/characters/${login ? `?login=${encodeURIComponent(login)}` : ''}`),
  character: (login: string, charId: number) =>
    request<ApiGameCharacter>(
      `/customer/server/characters/${charId}/?login=${encodeURIComponent(login)}`,
    ),
  servicePrices: () => request<ApiServicePrices>('/customer/server/services/'),
  purchaseSlots: (quantity: number) =>
    request<{ extra_slots: number; paid: string }>('/customer/server/accounts/slots/', {
      method: 'POST',
      body: JSON.stringify({ quantity }),
    }),
  changeNickname: (login: string, char_id: number, name: string, request_key?: string) =>
    request('/customer/server/characters/nickname/', {
      method: 'POST',
      body: JSON.stringify({ login, char_id, name, request_key }),
    }),
  changeSex: (login: string, char_id: number, sex: 'M' | 'F', request_key?: string) =>
    request('/customer/server/characters/sex/', {
      method: 'POST',
      body: JSON.stringify({ login, char_id, sex, request_key }),
    }),
  unstuck: (login: string, char_id: number) =>
    request('/customer/server/characters/unstuck/', {
      method: 'POST',
      body: JSON.stringify({ login, char_id }),
    }),
  teleport: (login: string, char_id: number, town: string, request_key?: string) =>
    request('/customer/server/characters/teleport/', {
      method: 'POST',
      body: JSON.stringify({ login, char_id, town, request_key }),
    }),
  changeAppearance: (
    login: string,
    char_id: number,
    hair_style: number,
    hair_color: number,
    face: number,
    request_key?: string,
  ) =>
    request('/customer/server/characters/appearance/', {
      method: 'POST',
      body: JSON.stringify({ login, char_id, hair_style, hair_color, face, request_key }),
    }),
  clearKarma: (login: string, char_id: number, request_key?: string) =>
    request('/customer/server/characters/karma/', {
      method: 'POST',
      body: JSON.stringify({ login, char_id, request_key }),
    }),
  clearPk: (login: string, char_id: number, request_key?: string) =>
    request('/customer/server/characters/pk/', {
      method: 'POST',
      body: JSON.stringify({ login, char_id, request_key }),
    }),
  characterSkills: (charId: number, login?: string) =>
    request<ApiGameSkill[]>(
      `/customer/server/characters/${charId}/skills/${login ? `?login=${encodeURIComponent(login)}` : ''}`,
    ),
  createCharacter: (payload: {
    login: string
    name: string
    race: number
    class_id: number
    sex: number
    hair_style?: number
    hair_color?: number
    face?: number
  }) =>
    request<ApiGameCharacter>('/customer/server/characters/create/', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
}

export const inventoryApi = {
  dashboard: (login?: string) =>
    request<ApiInventoryRow[]>(`/customer/inventory/${login ? `?login=${encodeURIComponent(login)}` : ''}`),
  gameItems: (charId: number, login?: string) =>
    request<ApiGameItem[]>(
      `/customer/inventory/characters/${charId}/items/${login ? `?login=${encodeURIComponent(login)}` : ''}`,
    ),
  equipment: (charId: number, login?: string) =>
    request<ApiCharacterEquipmentItem[]>(
      `/customer/inventory/characters/${charId}/equipment/${login ? `?login=${encodeURIComponent(login)}` : ''}`,
    ),
  withdraw: (payload: {
    login?: string
    char_id: number
    item_id: number
    quantity: number
    enchant: number
    modifiers?: ApiItemModifiers
  }) =>
    request('/customer/inventory/withdraw/', { method: 'POST', body: JSON.stringify(payload) }),
  deposit: (payload: {
    login?: string
    inventory_id: string
    item_id: number
    quantity: number
    enchant: number
    modifiers?: ApiItemModifiers
  }) => request('/customer/inventory/deposit/', { method: 'POST', body: JSON.stringify(payload) }),
  trade: (payload: {
    origin_inventory_id: string
    destination_inventory_id: string
    item_id: number
    quantity: number
    enchant: number
    modifiers?: ApiItemModifiers
  }) => request('/customer/inventory/trade/', { method: 'POST', body: JSON.stringify(payload) }),
}
