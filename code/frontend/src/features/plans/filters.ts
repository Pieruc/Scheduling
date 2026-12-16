import type { PlanRequest } from '@/api/types/plans'
import { msg } from '@/i18n/core'
import { DEFAULT_PERIOD, PERIOD_OPTIONS, type PeriodFilter } from '@/lib/period'
import { plansMessages } from './messages'

export { DEFAULT_PERIOD, PERIOD_OPTIONS, type PeriodFilter }

/** Filtro per stato: si applica alla richiesta, guardando i suoi piani */
export type StatusFilter = 'all' | 'TO_REVIEW' | 'APPROVED' | 'REJECTED' | 'PENDING' | 'FAILED'

const STATUS_KEY = {
  all: 'allStatuses',
  TO_REVIEW: 'toReview',
  APPROVED: 'approved',
  REJECTED: 'rejected',
  PENDING: 'processing',
  FAILED: 'failed',
} as const

/** Le etichette si leggono al momento dell'uso, nella lingua scelta */
export const STATUS_OPTIONS: { value: StatusFilter; readonly label: string }[] = (
  Object.keys(STATUS_KEY) as StatusFilter[]
).map((value) => ({
  value,
  get label() {
    return msg(plansMessages)[STATUS_KEY[value]]
  },
}))

export type Filters = { q: string; status: StatusFilter; period: PeriodFilter }

/** Legge i filtri dall'indirizzo (?q=…&stato=…&periodo=…), scartando i valori sconosciuti */
export function readFilters(params: URLSearchParams): Filters {
  const status = params.get('stato') as StatusFilter | null
  const period = params.get('periodo') as PeriodFilter | null
  return {
    q: params.get('q') ?? '',
    status: STATUS_OPTIONS.some((o) => o.value === status) ? status! : 'all',
    period: PERIOD_OPTIONS.some((o) => o.value === period) ? period! : DEFAULT_PERIOD,
  }
}

function matchesStatus(r: PlanRequest, status: StatusFilter): boolean {
  switch (status) {
    case 'all':
      return true
    case 'PENDING':
    case 'FAILED':
      return r.status === status
    case 'TO_REVIEW':
      return r.plans.some((p) => p.status === 'PROPOSED')
    case 'APPROVED':
      return r.plans.some((p) => p.status === 'APPROVED')
    case 'REJECTED':
      return r.plans.some((p) => p.status === 'REJECTED')
  }
}

/** Cerca nel codice e nel nome della richiesta, nelle commesse e nei codici dei piani */
function matchesQuery(r: PlanRequest, q: string): boolean {
  const needle = q.trim().toLowerCase()
  if (!needle) return true
  return [r.id, r.label, ...r.orderIds, ...r.plans.map((p) => p.id)].some((text) =>
    text.toLowerCase().includes(needle),
  )
}

/**
 * Filtra l'elenco nel browser. Con molte richieste conviene farlo fare al backend
 * (PROPOSTA §8: parametri q, status, from su GET /plan-requests).
 */
export function applyFilters(requests: PlanRequest[], f: Filters, now: number): PlanRequest[] {
  const from = f.period === 'all' ? -Infinity : now - Number(f.period) * 86_400_000
  return requests.filter(
    (r) => Date.parse(r.createdAt) >= from && matchesStatus(r, f.status) && matchesQuery(r, f.q),
  )
}
