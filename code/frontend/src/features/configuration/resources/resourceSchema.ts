import { z } from 'zod'
import type { Resource, ResourceInput } from '@/api/types/config'
import { zodMessages } from '@/i18n/core'
import { configMessages } from '../messages'

const t = zodMessages(configMessages)

/** Regole del form di una risorsa: tutte qui, con i messaggi nella lingua scelta. */
export const resourceSchema = z.object({
  id: z
    .string()
    .trim()
    .min(1, t('enterCode'))
    .regex(/^[A-Z0-9-]+$/, t('codeFormat')),
  name: z.string().trim().min(1, t('enterName')),
  type: z.enum(['MACHINE', 'PERSON', 'ROOM']),
  capacity: z.number(t('capacityRequired')).int().min(1, t('atLeastOne')),
  // Facoltative, come nel backend: una risorsa senza competenze si usa scegliendola nelle attività
  skills: z.array(z.string()),
  calendarId: z.string().min(1, t('chooseCalendar')),
  costPerHour: z.number().min(0, t('notNegative')).nullable(),
  unavailability: z.array(
    z
      .object({
        from: z.date(t('chooseStart')),
        to: z.date(t('chooseEnd')),
        reason: z.string().trim().min(1, t('writeReason')),
      })
      .refine((u) => u.to > u.from, {
        ...t('endAfterStart'),
        path: ['to'],
      }),
  ),
})

export type ResourceFormValues = z.infer<typeof resourceSchema>

/** Valori iniziali: una risorsa esistente oppure una nuova vuota. */
export function toFormValues(resource?: Resource): ResourceFormValues {
  return {
    id: resource?.id ?? '',
    name: resource?.name ?? '',
    type: resource?.type ?? 'MACHINE',
    capacity: resource?.capacity ?? 1,
    skills: resource?.skills ?? [],
    calendarId: resource?.calendarId ?? 'CAL-2TURNI',
    costPerHour: resource?.costPerHour ?? null,
    unavailability: (resource?.unavailability ?? []).map((u) => ({
      from: new Date(u.from),
      to: new Date(u.to),
      reason: u.reason,
    })),
  }
}

/** Dal form al corpo della richiesta (date in ISO). */
export function toInput(values: ResourceFormValues): ResourceInput {
  return {
    ...values,
    unavailability: values.unavailability.map((u) => ({
      from: u.from.toISOString(),
      to: u.to.toISOString(),
      reason: u.reason,
    })),
  }
}
