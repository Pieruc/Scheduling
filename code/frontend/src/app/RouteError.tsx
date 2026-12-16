import { Button } from 'primereact/button'
import { isRouteErrorResponse, useNavigate, useRouteError } from 'react-router'
import { PageHeader } from '@/components/PageHeader'
import { defineMessages, useMessages } from '@/i18n/core'

const messages = defineMessages(
  {
    notFound: 'Page not found',
    broken: 'Something went wrong',
    notFoundText: 'The address does not match any page.',
    home: 'Back to the dashboard',
  },
  {
    notFound: 'Pagina non trovata',
    broken: 'Qualcosa è andato storto',
    notFoundText: 'L’indirizzo non corrisponde a nessuna pagina.',
    home: 'Torna alla dashboard',
  },
)

/** Mostrata quando la pagina non esiste o una pagina va in errore. */
export function RouteError() {
  const error = useRouteError()
  const navigate = useNavigate()
  const m = useMessages(messages)
  const notFound = isRouteErrorResponse(error) && error.status === 404

  return (
    <div style={{ padding: 32, display: 'flex', flexDirection: 'column', gap: 16 }}>
      <PageHeader
        title={notFound ? m.notFound : m.broken}
        subtitle={notFound ? m.notFoundText : String(error)}
      />
      <div>
        <Button label={m.home} icon="pi pi-home" onClick={() => navigate('/')} />
      </div>
    </div>
  )
}
