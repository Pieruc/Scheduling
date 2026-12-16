import type { ModelComponent, ModelVersionStatus } from '@/api/types/models'
import { msg, perLang } from '@/i18n/core'
import type { Tone } from '@/lib/labels'
import { modelMessages } from './messages'

const pct = perLang(
  (locale) => new Intl.NumberFormat(locale, { style: 'percent', maximumFractionDigits: 1 }),
)
const num = perLang((locale) => new Intl.NumberFormat(locale))
const sec = perLang((locale) => new Intl.NumberFormat(locale, { maximumFractionDigits: 2 }))

const formatPct = (v: number) => pct().format(v)
const formatNum = (v: number) => num().format(v)
/** 35 -> "35 ms", 420 -> "0.42 s" (it: "0,42 s") */
const formatMs = (ms: number) =>
  ms < 100 ? `${num().format(ms)} ms` : `${sec().format(ms / 1000)} s`

type TextKey = {
  [K in keyof typeof modelMessages.en]: (typeof modelMessages.en)[K] extends string ? K : never
}[keyof typeof modelMessages.en]

type MetricInfo = { readonly label: string; readonly hint: string; format: (v: number) => string }

/** Etichetta e spiegazione si leggono al momento dell'uso, nella lingua scelta */
function metric(label: TextKey, hint: TextKey, format: (v: number) => string): MetricInfo {
  return {
    get label() {
      return msg(modelMessages)[label]
    },
    get hint() {
      return msg(modelMessages)[hint]
    },
    format,
  }
}

/**
 * Le metriche che il backend può mandare, spiegate a parole. Quelle sconosciute non si
 * mostrano; quelle note ma assenti nemmeno (il contratto ne garantisce solo alcune).
 */
export const METRICS: Record<ModelComponent, Record<string, MetricInfo>> = {
  POLICY: {
    gapVsCpSat: metric('gap', 'gapHint', formatPct),
    winRateVsAtc: metric('winAtc', 'winAtcHint', formatPct),
    winRateVsEdd: metric('winEdd', 'winEddHint', formatPct),
    avgInferenceMs: metric('avgTime', 'avgTimePolicy', formatMs),
  },
  CONTEXT: {
    durationMape: metric('mape', 'mapeHint', formatPct),
    weeklyEstimates: metric('weekly', 'weeklyHint', formatNum),
    intervalCoverage: metric('coverage', 'coverageHint', formatPct),
    avgInferenceMs: metric('avgTime', 'avgTimeContext', formatMs),
  },
}

/** La metrica che riassume una versione nello storico */
export const MAIN_METRIC: Record<ModelComponent, string> = {
  POLICY: 'gapVsCpSat',
  CONTEXT: 'durationMape',
}

export const COMPONENT_LABEL: Record<ModelComponent, string> = {
  POLICY: 'M2 · Policy',
  CONTEXT: 'M1 · Context',
}

export const VERSION_STATUS = {
  ACTIVE: { label: 'active', tone: 'green' },
  CANDIDATE: { label: 'candidate', tone: 'blue' },
  RETIRED: { label: 'retired', tone: 'grey' },
} as const satisfies Record<ModelVersionStatus, { label: TextKey; tone: Tone }>
