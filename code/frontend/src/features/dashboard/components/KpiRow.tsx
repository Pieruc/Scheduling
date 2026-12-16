import { Skeleton } from 'primereact/skeleton'
import { ErrorState } from '@/components/ErrorState'
import { KpiCard } from '@/components/KpiCard'
import { formatPercent, formatPointsDelta } from '@/lib/format'
import { useKpis } from '../hooks'
import { useMessages } from '@/i18n/core'
import { dashboardMessages } from '../messages'
import styles from './dashboard.module.css'

/** I quattro indicatori della settimana in corso, confrontati con la precedente. */
export function KpiRow() {
  const { data, isPending, isError, error, refetch } = useKpis()
  const m = useMessages(dashboardMessages)

  if (isPending) {
    return (
      <div className={styles.kpiRow}>
        {[0, 1, 2, 3].map((i) => (
          <Skeleton key={i} height="106px" borderRadius="12px" />
        ))}
      </div>
    )
  }
  if (isError) return <ErrorState error={error} onRetry={() => refetch()} />

  const current = data.points.at(-1)
  const previous = data.points.at(-2)
  if (!current) {
    return (
      <p className={styles.empty} role="status">
        {m.kpisEmpty}
      </p>
    )
  }
  // Il backend manda null quando un indicatore non è calcolabile (es. nessuna attività finita)
  const pct = (v: number | null) => (v === null ? '—' : formatPercent(v))
  const onTimeDelta =
    previous && current.onTimeRate !== null && previous.onTimeRate !== null
      ? current.onTimeRate - previous.onTimeRate
      : 0

  return (
    <section aria-label={m.kpisLabel} className={styles.kpiRow}>
      <KpiCard
        label={m.onTime}
        value={pct(current.onTimeRate)}
        note={m.vsLast(formatPointsDelta(onTimeDelta))}
        noteTone={onTimeDelta > 0 ? 'good' : onTimeDelta < 0 ? 'bad' : 'neutral'}
      />
      <KpiCard
        label={m.lateOrders}
        value={String(current.lateOrders)}
        note={current.lateOrders > 0 ? m.lateNote : m.allOnTime}
        noteTone={current.lateOrders > 0 ? 'bad' : 'good'}
      />
      <KpiCard
        label={m.avgUtilization}
        value={pct(current.avgUtilization)}
        note={m.activeResources(data.utilizationByResource.length)}
      />
      <KpiCard label={m.adherence} value={pct(current.planAdherence)} note={m.adherenceNote} />
    </section>
  )
}
