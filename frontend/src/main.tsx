import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import App from './App'
import { initializeTrackingConsent } from './lib/tracking'
import { scrubSensitiveQueryForCurrentPath } from './lib/trackingPrivacy'
import { initializeMonitoring } from './observability'
import './i18n'
import './styles/global.css'

// Tira tokens de uso único da barra de endereço antes de tags e monitoramento lerem a URL.
scrubSensitiveQueryForCurrentPath()
initializeTrackingConsent()

const rootElement = document.getElementById('root')!

void initializeMonitoring(import.meta.env).then((errorHandlers) => {
  createRoot(rootElement, errorHandlers).render(
    <StrictMode>
      <App />
    </StrictMode>,
  )
})
