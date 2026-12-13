import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import App from './App'
import { initializeTrackingConsent } from './lib/tracking'
import { captureAttribution } from './lib/attribution'
import { scrubSensitiveQueryForCurrentPath } from './lib/trackingPrivacy'
import { initializeMonitoring } from './observability'
import './i18n'
import './styles/global.css'

// Tira tokens de uso único da barra de endereço antes de tags e monitoramento lerem a URL.
scrubSensitiveQueryForCurrentPath()
initializeTrackingConsent()
// Guarda UTMs e click IDs da entrada antes de redirecionamentos da SPA limparem a URL.
captureAttribution()

const rootElement = document.getElementById('root')!

void initializeMonitoring(import.meta.env).then((errorHandlers) => {
  createRoot(rootElement, errorHandlers).render(
    <StrictMode>
      <App />
    </StrictMode>,
  )
})
