import { useQuery } from '@tanstack/react-query'
import { useTranslation } from 'react-i18next'
import { resolveSiteBrand } from '../lib/site-brand'
import { serverApi } from '../services/api'

/** Nome público da equipe de atendimento ("Equipe <servidor>"), seguindo o nome configurado do servidor. */
export function useSupportTeamName() {
  const { t } = useTranslation('common')
  const info = useQuery({ queryKey: ['server-info'], queryFn: serverApi.info })
  return t('supportTeam', { name: resolveSiteBrand(info.data).name })
}
