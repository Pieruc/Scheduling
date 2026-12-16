import { defineMessages, msg, perLang } from '@/i18n/core'

/** Formati di numeri, durate e date usati in tutta l'app, nella lingua scelta. */

/**
 * Ore di una "giornata" nelle durate dei piani: due turni da 4 h.
 * Ipotesi da confermare con backend e AI (FRONTEND_STRUTTURA §8).
 */
export const WORKDAY_HOURS = 8

const percent = perLang(
  (locale) => new Intl.NumberFormat(locale, { style: 'percent', maximumFractionDigits: 0 }),
)
const euro = perLang(
  (locale) =>
    new Intl.NumberFormat(locale, {
      style: 'currency',
      currency: 'EUR',
      maximumFractionDigits: 0,
      // In italiano Intl non separa le migliaia sotto 10.000 ("9600 €"): lo forziamo ("9.600 €")
      useGrouping: 'always',
    }),
)
const time = perLang(
  (locale) => new Intl.DateTimeFormat(locale, { hour: 'numeric', minute: '2-digit' }),
)
const dayMonth = perLang(
  (locale) => new Intl.DateTimeFormat(locale, { day: 'numeric', month: 'short' }),
)

const messages = defineMessages(
  {
    day: 'd',
    today: 'today',
    yesterday: 'yesterday',
    tomorrow: 'tomorrow',
    unchanged: 'unchanged',
    points: (n: number) => (n === 1 ? 'point' : 'points'),
  },
  {
    day: 'g',
    today: 'oggi',
    yesterday: 'ieri',
    tomorrow: 'domani',
    unchanged: 'invariata',
    points: (n: number) => (n === 1 ? 'punto' : 'punti'),
  },
)

/** 0.78 -> "78%" */
export const formatPercent = (value: number) => percent().format(value)

/** 9600 -> "9.600 €" */
export const formatEuro = (value: number) => euro().format(value)

/** Minuti di lavoro -> "4 d 6 h" (it: "4 g 6 h"), "6 h", "45 min", "0 h" */
export function formatWorkDuration(minutes: number): string {
  if (minutes <= 0) return '0 h'
  if (minutes < 60) return `${Math.round(minutes)} min`
  const totalHours = Math.round(minutes / 60)
  const days = Math.floor(totalHours / WORKDAY_HOURS)
  const hours = totalHours % WORKDAY_HOURS
  if (days === 0) return `${hours} h`
  const d = msg(messages).day
  return hours === 0 ? `${days} ${d}` : `${days} ${d} ${hours} h`
}

/** Minuti -> "6 h", "1 h 30", "45 min" (per ritardi e straordinari) */
export function formatHours(minutes: number): string {
  if (minutes <= 0) return '0 h'
  if (minutes < 60) return `${Math.round(minutes)} min`
  const h = Math.floor(minutes / 60)
  const m = Math.round(minutes % 60)
  return m === 0 ? `${h} h` : `${h} h ${String(m).padStart(2, '0')}`
}

/** Data ISO -> "today, 09:15", "yesterday, 17:40", "10 Nov, 08:30" */
export function formatDateTime(iso: string, now = new Date()): string {
  const date = new Date(iso)
  const startOfDay = (d: Date) => new Date(d.getFullYear(), d.getMonth(), d.getDate()).getTime()
  const diffDays = Math.round((startOfDay(now) - startOfDay(date)) / 86_400_000)
  const m = msg(messages)
  const day =
    diffDays === 0
      ? m.today
      : diffDays === 1
        ? m.yesterday
        : diffDays === -1
          ? m.tomorrow
          : dayMonth().format(date)
  return `${day}, ${time().format(date)}`
}

/** Variazione in punti percentuali: 0.03 -> "+3 points", -0.02 -> "−2 points" */
export function formatPointsDelta(delta: number): string {
  const points = Math.round(delta * 100)
  const m = msg(messages)
  if (points === 0) return m.unchanged
  return `${points > 0 ? '+' : '−'}${Math.abs(points)} ${m.points(Math.abs(points))}`
}

const weekdayDay = perLang(
  (locale) => new Intl.DateTimeFormat(locale, { weekday: 'short', day: 'numeric', month: 'short' }),
)

/** Intervallo -> "Thu 19 Nov, 08:00 – 17:00" (stesso giorno) o "Thu 19 Nov, 10:42 – Fri 20 Nov, 17:00" */
export function formatRange(fromIso: string, toIso: string): string {
  const from = new Date(fromIso)
  const to = new Date(toIso)
  const sameDay = from.toDateString() === to.toDateString()
  const start = `${weekdayDay().format(from)}, ${time().format(from)}`
  return sameDay
    ? `${start} – ${time().format(to)}`
    : `${start} – ${weekdayDay().format(to)}, ${time().format(to)}`
}

/** Data ISO -> "Fri 20 Nov" (it: "ven 20 nov") */
export const formatShortDate = (iso: string) => weekdayDay().format(new Date(iso))

/** Data ISO -> "13:30" */
export const formatTime = (iso: string) => time().format(new Date(iso))
