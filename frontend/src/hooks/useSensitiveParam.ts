import { useMemo } from 'react'
import { useSearchParams } from 'react-router-dom'
import { scrubSensitiveQuery } from '../lib/trackingPrivacy'

/**
 * Lê um segredo de uso único da URL (token de e-mail, código OAuth, link_token).
 *
 * `main.tsx` tira esses parâmetros da barra de endereço antes de carregar React,
 * métricas e monitoramento; o valor fica salvo no `history.state`. Este hook
 * devolve o valor do roteador quando ele ainda existe (navegação interna e
 * testes com MemoryRouter) ou o valor salvo pela limpeza inicial.
 */
export function useSensitiveParam(key: string): string {
  const [params] = useSearchParams()
  const fromRouter = params.get(key)
  const saved = useMemo(() => scrubSensitiveQuery([key])[key], [key])
  return fromRouter ?? saved ?? ''
}
