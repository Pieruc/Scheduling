import { Skeleton } from 'primereact/skeleton'
import { ErrorState } from '@/components/ErrorState'
import { PageHeader } from '@/components/PageHeader'
import { useCan } from '@/features/auth/authContext'
import { FallbackCard } from './components/FallbackCard'
import { ModelCard } from './components/ModelCard'
import { VersionHistory } from './components/VersionHistory'
import { useMessages } from '@/i18n/core'
import { useActiveModels, useModelsStatus } from './hooks'
import { modelMessages } from './messages'
import styles from './components/modelInfo.module.css'

/** Stato dei servizi in cima alla pagina */
function ServiceStatus() {
  const { data, isError } = useModelsStatus()
  const m = useMessages(modelMessages)
  if (isError) return <p className={styles.statusUnknown}>{m.statusUnknown}</p>
  if (!data) return <Skeleton width="320px" height="32px" />
  const items = [{ ok: data.aiServiceUp, on: m.aiUp, off: m.aiDown }]
  return (
    <ul className={styles.status} aria-label={m.servicesStatus}>
      {items.map((i) => (
        <li key={i.on} className={i.ok ? styles.statusOk : styles.statusDown}>
          <i className={`pi ${i.ok ? 'pi-check-circle' : 'pi-times-circle'}`} aria-hidden="true" />
          {i.ok ? i.on : i.off}
        </li>
      ))}
      {!data.aiServiceUp && <li className={styles.statusDown}>{m.noNewRequests}</li>}
    </ul>
  )
}

/** Mockup v2, schermata 9: /modello (sola lettura) */
export function ModelInfoPage() {
  const active = useActiveModels()
  const status = useModelsStatus()
  const isAdmin = useCan('admin')
  const m = useMessages(modelMessages)

  return (
    <>
      <PageHeader title={m.title} subtitle={m.subtitle} />
      <ServiceStatus />

      {active.isPending && (
        <div className={styles.models}>
          <Skeleton height="320px" />
          <Skeleton height="320px" />
        </div>
      )}
      {active.isError && <ErrorState error={active.error} onRetry={() => active.refetch()} />}
      {active.data && (
        <div className={styles.models}>
          <ModelCard
            component="POLICY"
            title="M2 · Policy"
            role={m.policyRole}
            model={active.data.policy}
            note={m.policyNote}
            fallback={m.policyFallback}
          />
          <ModelCard
            component="CONTEXT"
            title="M1 · Context"
            role={m.contextRole}
            model={active.data.context}
            note={m.contextNote}
            fallback={m.contextFallback}
          />
        </div>
      )}

      {status.data && <FallbackCard status={status.data} />}
      {/* Lo storico lo restituisce il backend solo all'amministratore (contratti A.7) */}
      {isAdmin && <VersionHistory />}
    </>
  )
}
