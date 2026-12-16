/** Filtro di periodo condiviso dagli elenchi (piani, audit) */
import { localized } from '@/i18n/core'

/** Periodo in giorni, oppure tutto lo storico */
export type PeriodFilter = '7' | '30' | '90' | 'all'

const PERIOD_LABEL = localized<PeriodFilter, string>({
  en: { '7': 'Last 7 days', '30': 'Last 30 days', '90': 'Last 90 days', all: 'All history' },
  it: {
    '7': 'Ultimi 7 giorni',
    '30': 'Ultimi 30 giorni',
    '90': 'Ultimi 90 giorni',
    all: 'Tutto lo storico',
  },
})

/** Le etichette si leggono al momento dell'uso, nella lingua scelta */
export const PERIOD_OPTIONS: { value: PeriodFilter; readonly label: string }[] = (
  ['7', '30', '90', 'all'] as const
).map((value) => ({
  value,
  get label() {
    return PERIOD_LABEL[value]
  },
}))

export const DEFAULT_PERIOD: PeriodFilter = '30'
