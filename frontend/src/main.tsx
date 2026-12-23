import { createRoot } from 'react-dom/client'
import { BrowserRouter, HashRouter } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import App from './app/App'
import './index.css'

function start() {
  const Router = location.protocol === 'file:' ? HashRouter : BrowserRouter
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false, refetchOnWindowFocus: false } },
  })
  createRoot(document.getElementById('root')!).render(
    <QueryClientProvider client={client}>
      <Router>
        <App />
      </Router>
    </QueryClientProvider>,
  )
}

// Vite removes this branch from a normal production build.
if (import.meta.env.MODE === 'rehearsal') {
  import('../demo/fixtures.js').then(start).catch(() => {
    document.getElementById('root')!.textContent =
      'Cannot load the demo. Open it in Chrome or Edge and allow local storage.'
  })
} else start()
