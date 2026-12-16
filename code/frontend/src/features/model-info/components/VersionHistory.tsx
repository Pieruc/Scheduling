import { Skeleton } from 'primereact/skeleton'
import { Card } from '@/components/Card'
import { ErrorState } from '@/components/ErrorState'
import { StatusTag } from '@/components/StatusTag'
import { formatShortDate } from '@/lib/format'
import { useModelVersions } from '../hooks'
import { COMPONENT_LABEL, MAIN_METRIC, METRICS, VERSION_STATUS } from '../metrics'
import { useMessages } from '@/i18n/core'
import { modelMessages } from '../messages'
import styles from './modelInfo.module.css'

/** Storico versioni: sotto i 768px ogni riga diventa una scheda */
export function VersionHistory() {
  const { data, isPending, isError, error, refetch } = useModelVersions()
  const m = useMessages(modelMessages)

  return (
    <Card title={m.history}>
      {isPending && <Skeleton height="220px" />}
      {isError && <ErrorState error={error} onRetry={() => refetch()} />}
      {data && data.length === 0 && <p className={styles.note}>{m.noVersions}</p>}
      {data && data.length > 0 && (
        <table className={styles.table}>
          <caption className="visually-hidden">{m.historyCaption}</caption>
          <thead>
            <tr>
              <th scope="col">{m.version}</th>
              <th scope="col">{m.model}</th>
              <th scope="col">{m.published}</th>
              <th scope="col">{m.mainMetric}</th>
              <th scope="col">{m.status}</th>
            </tr>
          </thead>
          <tbody>
            {data.map((v) => {
              const key = MAIN_METRIC[v.component]
              const info = METRICS[v.component][key]
              const status = VERSION_STATUS[v.status]
              return (
                <tr key={v.version}>
                  <th scope="row" className="mono">
                    {v.version}
                  </th>
                  <td data-label={m.model}>{COMPONENT_LABEL[v.component]}</td>
                  <td data-label={m.published}>{formatShortDate(v.publishedAt)}</td>
                  <td>
                    <span className={styles.metricLabelInline}>{info.label}: </span>
                    {key in v.metrics ? info.format(v.metrics[key]) : '—'}
                  </td>
                  <td>
                    <StatusTag label={m[status.label]} tone={status.tone} />
                  </td>
                </tr>
              )
            })}
          </tbody>
        </table>
      )}
      <p className={styles.note}>{m.historyNote}</p>
    </Card>
  )
}
