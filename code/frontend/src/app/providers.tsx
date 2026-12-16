import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { ReactQueryDevtools } from '@tanstack/react-query-devtools'
import { useContext, useEffect, type ReactNode } from 'react'
import { PrimeReactContext, PrimeReactProvider } from 'primereact/api'
import { ConfirmDialog } from 'primereact/confirmdialog'
import { ApiError } from '@/api/errors'
import { setupLocales } from '@/app/locale'
import { useLang } from '@/i18n/core'
import { ToastProvider } from '@/app/toast/ToastProvider'
import { AuthProvider } from '@/features/auth/AuthProvider'

setupLocales()

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      // I dati restano "freschi" 30 s: cambiando pagina non si ricaricano subito.
      staleTime: 30_000,
      refetchOnWindowFocus: false,
      // Gli errori 4xx (dati sbagliati, non trovato, permessi) non si risolvono riprovando.
      retry: (failureCount, error) =>
        !(error instanceof ApiError && error.status >= 400 && error.status < 500) &&
        failureCount < 1,
    },
  },
})

/** PrimeReact legge la lingua solo al primo avvio: qui la riallineiamo a ogni cambio. */
function PrimeLocaleSync() {
  const lang = useLang()
  const prime = useContext(PrimeReactContext)
  useEffect(() => {
    prime?.setLocale?.(lang)
  }, [prime, lang])
  return null
}

/** Provider globali dell'app: componenti, dati, sessione e notifiche. */
export function Providers({ children }: { children: ReactNode }) {
  const lang = useLang()
  return (
    <PrimeReactProvider value={{ ripple: true, locale: lang }}>
      <PrimeLocaleSync />
      <QueryClientProvider client={queryClient}>
        <AuthProvider>
          <ToastProvider>{children}</ToastProvider>
        </AuthProvider>
        {/* Finestra di conferma condivisa: si apre con confirmDialog({...}) */}
        <ConfirmDialog />
        {/* Pannello di debug delle chiamate: c'è solo in sviluppo */}
        <ReactQueryDevtools initialIsOpen={false} buttonPosition="bottom-right" />
      </QueryClientProvider>
    </PrimeReactProvider>
  )
}
