import { Column } from 'primereact/column'
import { DataTable } from 'primereact/datatable'
import { Skeleton } from 'primereact/skeleton'
import { Link } from 'react-router'
import type { PlanRequest } from '@/api/types/plans'
import { Card } from '@/components/Card'
import { ErrorState } from '@/components/ErrorState'
import { StatusTag } from '@/components/StatusTag'
import { formatDateTime, formatEuro, formatWorkDuration } from '@/lib/format'
import { requestStatus, solverLabel, VARIANT_LABEL } from '@/lib/labels'
import { useResources } from '@/features/configuration/hooks'
import { requestTitle } from '@/features/plans/requestText'
import { useRecentPlanRequests } from '../hooks'
import { useMessages } from '@/i18n/core'
import { dashboardMessages } from '../messages'
import styles from './dashboard.module.css'

/** Un valore unico o un intervallo "min – max" sui piani della richiesta */
function range(values: number[], format: (v: number) => string) {
  if (values.length === 0) return '—'
  const min = Math.min(...values)
  const max = Math.max(...values)
  return min === max ? format(min) : `${format(min)} – ${format(max)}`
}

function requestHref(r: PlanRequest) {
  if (r.plans.length === 1) return `/piani/${r.plans[0].id}`
  return `/piani/richieste/${r.id}`
}

export function RecentRequestsCard() {
  const { data, isPending, isError, error, refetch } = useRecentPlanRequests()
  const resources = useResources()
  const m = useMessages(dashboardMessages)

  return (
    <Card title={m.recentPlans} action={<Link to="/piani">{m.allPlans}</Link>}>
      {isPending && <Skeleton height="200px" />}
      {isError && <ErrorState error={error} onRetry={() => refetch()} />}
      {data && (
        <DataTable
          value={data}
          dataKey="id"
          size="small"
          className={styles.table}
          stripedRows={false}
        >
          <Column
            header={m.request}
            body={(r: PlanRequest) => (
              <div>
                <Link to={requestHref(r)}>{requestTitle(r, resources.data)}</Link>
                <div className={styles.sub}>
                  {r.plans.length > 1
                    ? m.plansCount(r.plans.length)
                    : r.plans[0]?.variant
                      ? VARIANT_LABEL[r.plans[0].variant]
                      : ''}
                </div>
              </div>
            )}
          />
          <Column header={m.created} body={(r: PlanRequest) => formatDateTime(r.createdAt)} />
          <Column
            header={m.generatedBy}
            body={(r: PlanRequest) => {
              // il piano raccomandato (Bilanciato): l'Economico può venire da una regola
              const p = r.plans.find((x) => x.id === r.recommendedPlanId) ?? r.plans[0]
              return p ? solverLabel(p.solver, p.modelVersion) : '—'
            }}
          />
          <Column
            header={m.totalDuration}
            body={(r: PlanRequest) =>
              range(
                r.plans.flatMap((p) => (p.kpis ? [p.kpis.makespanMin] : [])),
                formatWorkDuration,
              )
            }
          />
          <Column
            header={m.estimatedCost}
            body={(r: PlanRequest) =>
              range(
                r.plans.flatMap((p) => (p.kpis ? [p.kpis.estimatedCost] : [])),
                formatEuro,
              )
            }
          />
          <Column
            header={m.status}
            body={(r: PlanRequest) => {
              const s = requestStatus(r)
              return <StatusTag label={s.label} tone={s.tone} />
            }}
          />
        </DataTable>
      )}
    </Card>
  )
}
