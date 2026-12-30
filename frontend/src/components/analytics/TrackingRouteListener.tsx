import { useEffect, useRef } from 'react'
import { useLocation } from 'react-router-dom'
import { noteEngagementPage, startEngagementTracking } from '../../lib/engagement'
import { trackEngagement, trackPageView } from '../../lib/tracking'

/**
 * Componente invisível montado dentro do BrowserRouter: dispara page views automáticos a cada
 * navegação de rota na SPA e alimenta a contagem de permanência (`lib/engagement.ts`).
 */
export function TrackingRouteListener() {
  const location = useLocation()
  const lastPath = useRef<string | null>(null)

  useEffect(() => startEngagementTracking(trackEngagement), [])

  useEffect(() => {
    const fullPath = location.pathname + location.search
    if (lastPath.current === fullPath) return
    lastPath.current = fullPath

    trackPageView(fullPath, typeof document !== 'undefined' ? document.title : undefined)
    noteEngagementPage(location.pathname)
  }, [location.pathname, location.search])

  return null
}
