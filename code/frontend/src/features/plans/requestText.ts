import type { Resource } from '@/api/types/config'
import type { PlanRequest } from '@/api/types/plans'
import { defineMessages, msg } from '@/i18n/core'

const messages = defineMessages(
  {
    downtime: (name: string) => `${name} downtime`,
    urgent: (order: string) => `${order} urgent`,
    delay: (order: string) => `${order} delay`,
    noReason: 'The server did not give a reason.',
    activityOf: 'activity $2 of $1',
    reschedule: (plan: string, event: string) => `Rescheduling of ${plan} (${event})`,
  },
  {
    downtime: (name: string) => `fermo di ${name}`,
    urgent: (order: string) => `${order} urgente`,
    delay: (order: string) => `ritardo di ${order}`,
    noReason: 'Il server non ha indicato il motivo.',
    activityOf: 'attività $2 di $1',
    reschedule: (plan: string, event: string) => `Ripianificazione di ${plan} (${event})`,
  },
)

/** L'evento di una ripianificazione in parole, con i nomi delle macchine invece dei codici */
export function eventText(request: PlanRequest, resources: Resource[] | undefined): string {
  const e = request.event
  if (!e) return request.label
  if (e.type === 'RESOURCE_DOWN') {
    const name = resources?.find((r) => r.id === e.resourceId)?.name ?? e.resourceId
    return msg(messages).downtime(name)
  }
  return e.type === 'URGENT_ORDER'
    ? msg(messages).urgent(e.orderId)
    : msg(messages).delay(e.orderId)
}

/**
 * Il backend spiega il fallimento in una riga, ripetuta per ogni variante
 * ("Nessun piano ammissibile. ECONOMIC: a, b; BALANCED: a, b; ..."): la si divide nei
 * singoli motivi, senza doppioni. I motivi "stimata con un valore di default" sono avvisi,
 * non la causa, e si mostrano a parte.
 */
export function failureReasons(error: string | undefined): { causes: string[]; notes: string[] } {
  if (!error) return { causes: [msg(messages).noReason], notes: [] }
  const all = error
    .replace(/^Nessun piano ammissibile\.\s*/, '')
    .split(/;\s*/)
    .map((part) => part.replace(/^(ECONOMIC|BALANCED|FAST):\s*/, ''))
    // Un nuovo motivo comincia con un numero o con una parola maiuscola (non con "C-104")
    .flatMap((part) => part.split(/,\s(?=\d+ |[A-ZÀ-Ý][a-zà-ù])/))
    .map((r) => r.trim().replace(/([A-Z][\w-]*)\/([\w-]+)/g, msg(messages).activityOf))
    .filter(Boolean)
  const unique = [...new Set(all)]
  const isNote = (r: string) => /valore di default/.test(r)
  const causes = unique.filter((r) => !isNote(r))
  return {
    causes: causes.length ? causes : unique,
    notes: causes.length ? unique.filter(isNote) : [],
  }
}

/** Titolo di una richiesta negli elenchi: per le ripianificazioni, con il nome della macchina */
export function requestTitle(request: PlanRequest, resources: Resource[] | undefined): string {
  return request.rescheduleOf && request.event
    ? msg(messages).reschedule(request.rescheduleOf, eventText(request, resources))
    : request.label
}
