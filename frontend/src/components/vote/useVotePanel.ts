import { useEffect, useMemo, useState } from 'react'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import toast from 'react-hot-toast'
import { useTranslation } from 'react-i18next'
import { useAsyncAction } from '../../hooks/useAsyncAction'
import { voteApi, type Reward, type VoteSite } from '../../services/api'
import { clockOffset, remainingMs } from '../../lib/vote'
import { trackVote } from '../../lib/tracking'

export const VOTE_PANEL_KEY = ['vote-panel'] as const

function useTicker(intervalMs: number) {
  const [now, setNow] = useState(() => Date.now())
  useEffect(() => {
    const timer = window.setInterval(() => setNow(Date.now()), intervalMs)
    return () => window.clearInterval(timer)
  }, [intervalMs])
  return now
}

/** Estado da página de votos: consulta, relógio sincronizado, topsites abertos e resgate. */
export function useVotePanel() {
  const { t } = useTranslation('panel')
  const client = useQueryClient()
  const query = useQuery({ queryKey: VOTE_PANEL_KEY, queryFn: voteApi.panel })
  const action = useAsyncAction()
  const [claiming, setClaiming] = useState<string | null>(null)
  const [opened, setOpened] = useState<Record<string, boolean>>({})
  const [character, setCharacter] = useState('')
  const tick = useTicker(1000)
  const offset = useMemo(() => clockOffset(query.data?.server_time), [query.data?.server_time])
  const now = tick + offset

  const characters = query.data?.characters ?? []
  const selected = characters.find((row) => `${row.login}:${row.char_id}` === character) ?? characters[0]

  // Quando um intervalo termina, a consulta é refeita para liberar o cartão com o estado real.
  const sites = query.data?.sites
  const expired = sites?.some((site) => site.next_vote_at && remainingMs(site.next_vote_at, now) === 0)
  useEffect(() => {
    if (expired) void client.invalidateQueries({ queryKey: VOTE_PANEL_KEY })
  }, [expired, client])

  function rewardText(rewards: Reward[]) {
    return rewards
      .map((reward) => `${reward.quantity}× ${reward.name || t(`programs.rewardKinds.${reward.kind}`, { defaultValue: reward.kind })}`)
      .join(', ')
  }

  async function claim(site: VoteSite) {
    setClaiming(site.id)
    const target = query.data?.delivery_mode === 'character' && selected ? { login: selected.login, char_id: selected.char_id } : undefined
    const result = await action.run(async () => {
      const response = await voteApi.claim(site.id, target)
      client.setQueryData(VOTE_PANEL_KEY, response.panel)
      return response
    })
    setClaiming(null)
    if (!result.ok) {
      await client.invalidateQueries({ queryKey: VOTE_PANEL_KEY })
      return false
    }
    const { granted, combo } = result.value
    trackVote(site.name)
    toast.success(granted.length ? t('vote.claimToast', { site: site.name, rewards: rewardText(granted) }) : t('vote.claimNoLuck', { site: site.name }))
    if (combo?.length) toast.success(t('vote.comboToast', { rewards: rewardText(combo) }))
    setOpened((current) => ({ ...current, [site.id]: false }))
    return true
  }

  return {
    query,
    now,
    error: action.error,
    claiming,
    opened,
    markOpened: (site: VoteSite) => setOpened((current) => ({ ...current, [site.id]: true })),
    claim,
    characters,
    selected,
    selectCharacter: setCharacter,
  }
}
