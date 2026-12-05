import { request } from '../infra/http'
import { sendJson } from './jsonRequest'
import type { Reward } from './games.service'

/** Recompensa de voto: formato dos jogos com chance opcional (1–100). */
export type VoteReward = Reward

export type VoteSite = {
  id: string
  name: string
  provider: string
  homepage: string
  banner_url: string
  vote_url: string
  cooldown_hours: number
  last_vote_at: string | null
  next_vote_at: string | null
  available: boolean
  rewards: VoteReward[]
}

export type VoteCharacter = { login: string; char_id: number; name: string; level: number; online: boolean }

export type VoteHistoryRow = {
  id: string
  kind: 'vote' | 'combo'
  topsite: string
  rewards: Reward[]
  delivered_to: string
  created_at: string
}

export type VoteRankingRow = { position: number; name: string; votes: number }

export type VotePanel = {
  enabled: boolean
  delivery_mode: 'bag' | 'character'
  sites: VoteSite[]
  stats: { total: number; month: number; available: number }
  combo: { window_hours: number; rewards: VoteReward[]; progress: number; total: number; claimed: boolean } | null
  ranking: VoteRankingRow[]
  history: VoteHistoryRow[]
  characters: VoteCharacter[]
  server_time: string
}

export type VoteClaimResult = {
  granted: Reward[]
  combo: Reward[] | null
  delivered_to: string
  panel: VotePanel
}

export type VoteProvider = {
  code: string
  name: string
  homepage: string
  vote_url: string
  check_url: string
  requires: string[]
  identity: 'ip' | 'player_id'
}

export type VoteSettings = {
  enabled: boolean
  delivery_mode: 'bag' | 'character'
  ip_lock: boolean
  check_timeout: number
  combo_enabled: boolean
  combo_window_hours: number
  combo_rewards: VoteReward[]
  ranking_enabled: boolean
  ranking_size: number
}

export type StaffTopsite = {
  id: string
  name: string
  provider: string
  enabled: boolean
  position: number
  cooldown_hours: number
  banner_url: string
  vote_url: string
  check_url: string
  success_pattern: string
  server_id: string
  username: string
  has_api_key: boolean
  rewards: VoteReward[]
  missing: string[]
  stats: { today: number; month: number; total: number }
}

export type StaffTopsiteInput = Partial<Omit<StaffTopsite, 'id' | 'has_api_key' | 'missing' | 'stats'>> & {
  api_key?: string
  clear_api_key?: boolean
}

export type StaffVoteConfig = {
  settings: VoteSettings
  topsites: StaffTopsite[]
  providers: VoteProvider[]
  totals: { today: number; month: number; total: number }
  ranking: VoteRankingRow[]
}

export type TopsiteDiagnosis = { voted: boolean | null; detail: string; status: number; url: string; body: string }

export type StaffVoteClaim = VoteHistoryRow & { username: string; ip: string | null }

/** Página de votos do jogador: consulta e resgate por topsite. */
export const voteApi = {
  panel: () => request<VotePanel>('/customer/vote/'),
  claim: (topsiteId: string, character?: { login: string; char_id: number }) =>
    sendJson<VoteClaimResult>(`/customer/vote/${topsiteId}/claim/`, character ?? {}),
}

/** Configurador da equipe: ajustes, topsites, diagnóstico e auditoria de resgates. */
export const staffVoteApi = {
  config: () => request<StaffVoteConfig>('/staff/vote/'),
  saveSettings: (data: Partial<VoteSettings>) => sendJson<VoteSettings>('/staff/vote/', data, 'PUT'),
  saveTopsite: (data: StaffTopsiteInput, id?: string) =>
    sendJson<StaffTopsite>(`/staff/vote/topsites/${id ? `${id}/` : ''}`, data, id ? 'PATCH' : 'POST'),
  deleteTopsite: (id: string) => request<void>(`/staff/vote/topsites/${id}/`, { method: 'DELETE' }),
  testTopsite: (id: string, ip = '') => sendJson<TopsiteDiagnosis>(`/staff/vote/topsites/${id}/test/`, { ip }),
  claims: (q = '') =>
    request<{ results: StaffVoteClaim[] }>(`/staff/vote/claims/${q ? `?q=${encodeURIComponent(q)}` : ''}`),
}
