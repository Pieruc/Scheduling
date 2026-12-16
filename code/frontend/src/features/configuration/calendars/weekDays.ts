import type { Calendar } from '@/api/types/config'

/** 1 = lunedì ... 7 = domenica, con i nomi nella lingua scelta (5 gen 2026 è un lunedì) */
export function weekDays(locale: string) {
  const short = new Intl.DateTimeFormat(locale, { weekday: 'short' })
  const long = new Intl.DateTimeFormat(locale, { weekday: 'long' })
  return [1, 2, 3, 4, 5, 6, 7].map((n) => {
    const day = new Date(2026, 0, 4 + n)
    const s = short.format(day).replace('.', '')
    return { n, short: s[0].toUpperCase() + s.slice(1), long: long.format(day) }
  })
}

/** "08:00" -> "8", "13:30" -> "13:30" */
const hour = (t: string) => t.replace(/^0(?=\d)/, '').replace(/:00$/, '')

/**
 * Riepilogo dei turni nella lingua scelta: "Mon–Fri 8–12 / 13–17" (it: "Lun–Ven 8–12 / 13–17").
 * Lo ricalcola il frontend perché quello del backend è solo in italiano.
 */
export function shiftsText(
  c: Pick<Calendar, 'workDays' | 'shifts' | 'shiftsSummary'>,
  locale: string,
) {
  if (!c.workDays.length || !c.shifts.length) return c.shiftsSummary
  const names = weekDays(locale)
  const sorted = [...c.workDays].sort((a, b) => a - b)
  const contiguous = sorted.every((d, i) => i === 0 || d === sorted[i - 1] + 1)
  const name = (n: number) => names[n - 1]?.short ?? String(n)
  const days =
    contiguous && sorted.length > 2
      ? `${name(sorted[0])}–${name(sorted.at(-1)!)}`
      : sorted.map(name).join(', ')
  const shifts = c.shifts.map((s) => `${hour(s.start)}–${hour(s.end)}`).join(' / ')
  return `${days} ${shifts}`
}
