import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import App from './App.tsx'
import './styles/theme.css'
import './styles/app.css'

const root = document.getElementById('root')
if (!root) {
  throw new Error('Élément racine introuvable.')
}

createRoot(root).render(
  <StrictMode>
    <App />
  </StrictMode>,
)
