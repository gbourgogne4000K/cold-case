import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter } from 'react-router-dom'
import { ErreurApi } from './api/client'
import { App } from './App'
import { Garde } from './composants/base'
import { FournisseurAnnonces } from './composants/contextes'
import './styles.css'

const client = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 15_000, refetchOnWindowFocus: true,
      // Seule une coupure se retente : une erreur métier est une réponse.
      retry: (n, e) => e instanceof ErreurApi && e.horsLigne && n < 2, retryDelay: 800, networkMode: 'always',
    },
    mutations: { networkMode: 'always' },
  },
})

createRoot(document.getElementById('racine')!).render(
  <StrictMode>
    <QueryClientProvider client={client}>
      <BrowserRouter><Garde><FournisseurAnnonces><App /></FournisseurAnnonces></Garde></BrowserRouter>
    </QueryClientProvider>
  </StrictMode>,
)
