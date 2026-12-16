import { ERROR_MESSAGES } from '@/api/errorMessages'
import type { ProblemDetails } from '@/api/types/common'
import { defineMessages, msg } from '@/i18n/core'

/**
 * Errore restituito da qualunque chiamata al backend.
 * Il backend risponde con RFC 7807 (application/problem+json): status, title, detail ed
 * eventuali errori per campo. Se la risposta non è in quel formato (rete giù, proxy, ...)
 * i campi vengono riempiti con valori di ripiego.
 */
export class ApiError extends Error {
  readonly status: number
  readonly title: string
  readonly detail?: string
  readonly errors: NonNullable<ProblemDetails['errors']>

  constructor(problem: ProblemDetails) {
    super(problem.detail ?? problem.title)
    this.name = 'ApiError'
    this.status = problem.status
    this.title = problem.title
    this.detail = problem.detail
    // Messaggi per campo nella lingua scelta, dal codice, letti al momento dell'uso;
    // l'originale del backend resta il ripiego
    this.errors = (problem.errors ?? []).map((e) => ({
      ...e,
      get message() {
        return ERROR_MESSAGES[e.code] ?? e.message
      },
    }))
  }

  /** Nessuna risposta dal server (offline, server spento, CORS). */
  get isNetworkError() {
    return this.status === 0
  }
}

const messages = defineMessages(
  {
    unexpected: 'An unexpected error occurred.',
    network: 'The server is not responding. Check your connection and try again.',
    expired: 'Your session has expired: sign in again.',
    forbidden: 'You do not have permission for this action.',
    notFound: 'Item not found.',
    conflict: 'The data changed in the meantime: reload the page.',
    invalidFields: 'Some data is not valid: check the fields.',
    invalid: 'Some data is not valid.',
    unavailable: 'The service is not available right now. Try again shortly.',
  },
  {
    unexpected: 'Si è verificato un errore imprevisto.',
    network: 'Il server non risponde. Controlla la connessione e riprova.',
    expired: 'La sessione è scaduta: accedi di nuovo.',
    forbidden: 'Non hai i permessi per questa operazione.',
    notFound: 'Elemento non trovato.',
    conflict: 'I dati sono cambiati nel frattempo: ricarica la pagina.',
    invalidFields: 'Alcuni dati non sono validi: controlla i campi.',
    invalid: 'Alcuni dati non sono validi.',
    unavailable: 'Il servizio non è disponibile in questo momento. Riprova tra poco.',
  },
)

/** Messaggio da mostrare all'utente, nella lingua scelta, per ogni tipo di errore. */
export function errorMessage(error: unknown): string {
  const m = msg(messages)
  if (!(error instanceof ApiError)) return m.unexpected
  if (error.isNetworkError) return m.network
  // Un codice noto dice già il motivo preciso (409, 403, 422)
  for (const e of error.errors) {
    const known = ERROR_MESSAGES[e.code]
    if (known) return known
  }
  switch (error.status) {
    case 401:
      return m.expired
    case 403:
      return m.forbidden
    case 404:
      return m.notFound
    case 409:
      return m.conflict
    case 422:
      // Il backend vero riassume ("The request contains 2 errors"): i dettagli
      // vanno sotto i campi, qui basta un messaggio generico
      return error.errors.length ? m.invalidFields : (error.detail ?? m.invalid)
    case 503:
      return m.unavailable
    default:
      return error.detail ?? error.title
  }
}
