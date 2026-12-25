import '@fontsource/rozha-one/latin-400.css'
import '@fontsource/mukta/latin-400.css'
import '@fontsource/mukta/latin-600.css'
import '@fontsource/mukta/latin-700.css'
import '@fontsource/mukta/latin-ext-400.css'
import '@fontsource/mukta/latin-ext-600.css'
import '@fontsource/mukta/latin-ext-700.css'
import '@fontsource/mukta/devanagari-400.css'
import '@fontsource/mukta-malar/tamil-400.css'
import './index.css'
import { MutationCache, QueryCache, QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter } from 'react-router'
import { ApiError } from './api/client'
import { App } from './App'
import { signOut } from './auth'

const onError = (e: Error) => {
  if (e instanceof ApiError && e.status === 401) signOut()
}
const client = new QueryClient({
  queryCache: new QueryCache({ onError }),
  mutationCache: new MutationCache({ onError }),
  defaultOptions: {
    queries: { staleTime: 30_000, retry: (n, e) => n < 2 && !(e instanceof ApiError && e.status < 500) },
  },
})

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <QueryClientProvider client={client}>
      <BrowserRouter>
        <App />
      </BrowserRouter>
    </QueryClientProvider>
  </StrictMode>,
)
