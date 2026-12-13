import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import AccountStudio from './AccountStudio'

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <AccountStudio />
  </StrictMode>,
)
