import type { ResourceType } from '@/api/types/config'
import type { OrderStatus } from '@/api/types/orders'
import type { PlanRequest, PlanStatus, PlanVariant, Solver } from '@/api/types/plans'
import { defineMessages, localized, msg } from '@/i18n/core'

/** Tono di colore di un'etichetta di stato (vedi components/StatusTag) */
export type Tone = 'blue' | 'green' | 'red' | 'amber' | 'grey'

export const VARIANT_LABEL = localized<PlanVariant, string>({
  en: { ECONOMIC: 'Economical', BALANCED: 'Balanced', FAST: 'Fast' },
  it: { ECONOMIC: 'Economico', BALANCED: 'Bilanciato', FAST: 'Veloce' },
})

const messages = defineMessages(
  {
    manual: 'Planner edit',
    fallback: 'fallback',
    rule: (solver: string) => `${solver} rule`,
    pending: 'Processing',
    failed: 'Failed',
    approved: 'Approved',
    toReview: 'To review',
    superseded: 'Superseded',
    rejected: 'Rejected',
    high: 'High',
    medium: 'Medium',
    low: 'Low',
  },
  {
    manual: 'Modifica del pianificatore',
    fallback: 'riserva',
    rule: (solver: string) => `Regola ${solver}`,
    pending: 'In elaborazione',
    failed: 'Fallita',
    approved: 'Approvato',
    toReview: 'Da valutare',
    superseded: 'Sostituito',
    rejected: 'Rifiutato',
    high: 'Alta',
    medium: 'Media',
    low: 'Bassa',
  },
)

/** Chi ha generato un piano, in parole: "AI (POLICY v1.3)", "ATC rule (fallback)" */
export function solverLabel(solver: Solver, modelVersion: string | null): string {
  const m = msg(messages)
  if (solver === 'POLICY') {
    const version = modelVersion?.match(/(\d+\.\d+)/)?.[1]
    return version ? `AI (POLICY v${version})` : 'AI (POLICY)'
  }
  if (solver === 'MANUAL') return m.manual
  return solver === 'CP_SAT' ? `CP-SAT (${m.fallback})` : `${m.rule(solver)} (${m.fallback})`
}

/**
 * Stato complessivo di una richiesta, ricavato dai suoi piani:
 * in elaborazione, fallita, approvata, da valutare, rifiutata o sostituita.
 */
export function requestStatus(request: PlanRequest): { label: string; tone: Tone } {
  const m = msg(messages)
  if (request.status === 'PENDING') return { label: m.pending, tone: 'grey' }
  if (request.status === 'FAILED') return { label: m.failed, tone: 'red' }
  const statuses = request.plans.map((p) => p.status)
  if (statuses.includes('APPROVED')) return { label: m.approved, tone: 'green' }
  if (statuses.includes('PROPOSED')) return { label: m.toReview, tone: 'blue' }
  if (statuses.includes('SUPERSEDED')) return { label: m.superseded, tone: 'grey' }
  return { label: m.rejected, tone: 'red' }
}

export const RESOURCE_TYPE_LABEL = localized<ResourceType, string>({
  en: { MACHINE: 'Machine', PERSON: 'Person', ROOM: 'Room' },
  it: { MACHINE: 'Macchina', PERSON: 'Persona', ROOM: 'Stanza' },
})

/** Priorità di una commessa: 1 bassa, 2 media, 3 alta (contratti, A.3) */
export function priorityLabel(priority: number): { label: string; tone: Tone } {
  const m = msg(messages)
  if (priority >= 3) return { label: m.high, tone: 'red' }
  if (priority === 2) return { label: m.medium, tone: 'amber' }
  return { label: m.low, tone: 'grey' }
}

type Labelled = { label: string; tone: Tone }

export const ORDER_STATUS = localized<OrderStatus, Labelled>({
  en: {
    OPEN: { label: 'Open', tone: 'blue' },
    PLANNED: { label: 'Planned', tone: 'blue' },
    IN_PROGRESS: { label: 'In progress', tone: 'amber' },
    DONE: { label: 'Completed', tone: 'green' },
    CANCELLED: { label: 'Cancelled', tone: 'grey' },
  },
  it: {
    OPEN: { label: 'Aperta', tone: 'blue' },
    PLANNED: { label: 'Pianificata', tone: 'blue' },
    IN_PROGRESS: { label: 'In lavorazione', tone: 'amber' },
    DONE: { label: 'Completata', tone: 'green' },
    CANCELLED: { label: 'Annullata', tone: 'grey' },
  },
})

/** Come si presenta ogni variante nel confronto dei 3 piani (mockup v2, schermata 4) */
export const VARIANT_INFO = localized<PlanVariant, { letter: string; tagline: string; tone: Tone }>(
  {
    en: {
      ECONOMIC: { letter: 'A', tagline: 'Slower · cheaper', tone: 'green' },
      BALANCED: { letter: 'B', tagline: 'Trade-off', tone: 'blue' },
      FAST: { letter: 'C', tagline: 'Faster · more expensive', tone: 'amber' },
    },
    it: {
      ECONOMIC: { letter: 'A', tagline: 'Più lento · più economico', tone: 'green' },
      BALANCED: { letter: 'B', tagline: 'Compromesso', tone: 'blue' },
      FAST: { letter: 'C', tagline: 'Più veloce · più costoso', tone: 'amber' },
    },
  },
)

/**
 * Stato di un singolo piano. SUPERSEDED = "Discarded": un altro piano della stessa richiesta
 * (o una sua nuova versione) è stato approvato al suo posto.
 */
export const PLAN_STATUS = localized<PlanStatus, Labelled>({
  en: {
    PENDING: { label: 'Waiting', tone: 'grey' },
    PROPOSED: { label: 'To review', tone: 'blue' },
    APPROVED: { label: 'Approved', tone: 'green' },
    REJECTED: { label: 'Rejected', tone: 'red' },
    SUPERSEDED: { label: 'Discarded', tone: 'grey' },
    FAILED: { label: 'Failed', tone: 'red' },
  },
  it: {
    PENDING: { label: 'In attesa', tone: 'grey' },
    PROPOSED: { label: 'Da valutare', tone: 'blue' },
    APPROVED: { label: 'Approvato', tone: 'green' },
    REJECTED: { label: 'Rifiutato', tone: 'red' },
    SUPERSEDED: { label: 'Scartato', tone: 'grey' },
    FAILED: { label: 'Fallito', tone: 'red' },
  },
})
