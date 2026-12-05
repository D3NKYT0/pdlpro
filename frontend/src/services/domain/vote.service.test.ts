/** Contrato HTTP do vote: rota, verbo e payload de cada chamada. */
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { request } from '../infra/http'
import { staffVoteApi, voteApi } from './vote.service'

vi.mock('../infra/http', () => ({ request: vi.fn() }))
const send = vi.mocked(request)
beforeEach(() => { send.mockReset() })

type Contract = [name: string, call: () => Promise<unknown>, path: string, method?: string, body?: unknown]
const contracts: Contract[] = [
  ['vote.panel', () => voteApi.panel(), '/customer/vote/'],
  ['vote.claim bag', () => voteApi.claim('site'), '/customer/vote/site/claim/', 'POST', {}],
  ['vote.claim character', () => voteApi.claim('site', { login: 'hero', char_id: 7 }), '/customer/vote/site/claim/', 'POST', { login: 'hero', char_id: 7 }],
  ['staffVote.config', () => staffVoteApi.config(), '/staff/vote/'],
  ['staffVote.saveSettings', () => staffVoteApi.saveSettings({ ip_lock: false }), '/staff/vote/', 'PUT', { ip_lock: false }],
  ['staffVote.create', () => staffVoteApi.saveTopsite({ name: 'Top', provider: 'l2jbrasil' }), '/staff/vote/topsites/', 'POST', { name: 'Top', provider: 'l2jbrasil' }],
  ['staffVote.update', () => staffVoteApi.saveTopsite({ enabled: false }, 'site'), '/staff/vote/topsites/site/', 'PATCH', { enabled: false }],
  ['staffVote.delete', () => staffVoteApi.deleteTopsite('site'), '/staff/vote/topsites/site/', 'DELETE'],
  ['staffVote.test', () => staffVoteApi.testTopsite('site', '10.0.0.1'), '/staff/vote/topsites/site/test/', 'POST', { ip: '10.0.0.1' }],
  ['staffVote.claims', () => staffVoteApi.claims(), '/staff/vote/claims/'],
  ['staffVote.claims query', () => staffVoteApi.claims('joão & co'), '/staff/vote/claims/?q=jo%C3%A3o%20%26%20co'],
]

describe('vote.service', () => {
  it.each(contracts)('%s', async (_name, call, path, method = 'GET', body) => {
    const response = { marker: 'server-response' }
    send.mockResolvedValue(response)
    expect(await call()).toBe(response)
    const [actualPath, options] = send.mock.calls[0]
    expect(actualPath).toBe(path)
    expect(options?.method ?? 'GET').toBe(method)
    expect(options?.body === undefined ? undefined : JSON.parse(String(options.body))).toEqual(body)
  })

  it('propaga a falha do topsite para a tela', async () => {
    const error = new Error('VOTE_NOT_CONFIRMED')
    send.mockRejectedValue(error)
    await expect(voteApi.claim('site')).rejects.toBe(error)
  })
})
