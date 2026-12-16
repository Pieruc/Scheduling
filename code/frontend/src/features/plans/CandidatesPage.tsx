import { Skeleton } from 'primereact/skeleton'
import { Link, useParams } from 'react-router'
import type { PlanRequest, PlanRequestStage } from '@/api/types/plans'
import { Card } from '@/components/Card'
import { ErrorState } from '@/components/ErrorState'
import { useResources } from '@/features/configuration/hooks'
import type { RescheduleRetryState } from '@/features/plan-review/ReschedulePage'
import { PageHeader } from '@/components/PageHeader'
import { PipelineSteps, type Step, type StepState } from '@/components/PipelineSteps'
import { StatusTag } from '@/components/StatusTag'
import { solverLabel, VARIANT_LABEL } from '@/lib/labels'
import { BaselineComparison } from './components/BaselineComparison'
import { PlanCard } from './components/PlanCard'
import { intlLocale, msg, useMessages } from '@/i18n/core'
import { usePlanRequest } from './hooks'
import { plansMessages } from './messages'
import { eventText, failureReasons } from './requestText'
import styles from './components/plans.module.css'

const ORDER: PlanRequestStage[] = ['VALIDATION', 'CONTEXT', 'POLICY', 'BASELINES']
const STAGE_TEXT = {
  VALIDATION: 'stageValidation',
  CONTEXT: 'stageContext',
  POLICY: 'stagePolicy',
  BASELINES: 'stageBaselines',
} as const satisfies Record<PlanRequestStage, string>

function steps(request: PlanRequest): Step[] {
  const m = msg(plansMessages)
  const done = request.status === 'COMPLETED'
  const current = request.stage ? ORDER.indexOf(request.stage) : -1
  const state = (i: number): StepState =>
    done
      ? 'done'
      : request.status === 'FAILED'
        ? 'todo'
        : i < current
          ? 'done'
          : i === current
            ? 'current'
            : 'todo'
  return [
    { label: '1 · LLM', title: m.stepUnderstood, state: 'done' },
    { label: m.stepValidation, title: m.stepComplete, state: state(0) },
    { label: '3 · M1', title: m.stepDurations, state: state(1) },
    { label: '4 · M2', title: m.stepBuild, state: state(2) },
    { label: m.stepCompare, title: m.stepCompareTitle, state: state(3) },
  ]
}

/** Mockup v2, schermata 4: /piani/richieste/:requestId */
export function CandidatesPage() {
  const { requestId } = useParams()
  const { data: request, isPending, isError, error, refetch } = usePlanRequest(requestId)
  const resources = useResources()
  const m = useMessages(plansMessages)

  const crumb = (
    <nav aria-label={m.breadcrumb} className={styles.crumb}>
      <Link to="/piani">{m.title}</Link> › {m.request(requestId ?? '')}
    </nav>
  )

  if (isPending) {
    return (
      <>
        {crumb}
        <PageHeader title={m.compareTitle} />
        <Skeleton height="420px" />
      </>
    )
  }
  if (isError) {
    return (
      <>
        {crumb}
        <PageHeader title={m.compareTitle} />
        <ErrorState error={error} onRetry={() => refetch()} />
      </>
    )
  }

  const recommended = request.plans.find((p) => p.id === request.recommendedPlanId)
  const approvedPlan = request.plans.find((p) => p.status === 'APPROVED')
  const approved = approvedPlan?.variant ? VARIANT_LABEL[approvedPlan.variant] : approvedPlan?.id
  // il piano raccomandato (Bilanciato): l'Economico può venire da una regola, perché cerca solo il costo
  const policyPlan = recommended ?? request.plans[0]

  return (
    <>
      {crumb}
      <PageHeader
        title={
          approved
            ? m.approvedTitle(approved)
            : request.status === 'COMPLETED'
              ? m.readyTitle(request.plans.length)
              : request.status === 'FAILED'
                ? m.failedTitle
                : m.preparingTitle
        }
        subtitle={
          approvedPlan
            ? m.approvedSubtitle
            : request.status === 'COMPLETED'
              ? m.readySubtitle
              : request.status === 'FAILED'
                ? m.failedSubtitle
                : m.preparingSubtitle(request.label)
        }
        actions={
          request.status === 'COMPLETED' && policyPlan ? (
            <StatusTag
              label={m.generatedIn(
                (request.elapsedSeconds ?? 0).toLocaleString(intlLocale()),
                solverLabel(policyPlan.solver, policyPlan.modelVersion),
              )}
              tone="blue"
            />
          ) : undefined
        }
      />

      {request.rescheduleOf && (
        <p className={styles.rescheduleNote}>
          <i className="pi pi-refresh" aria-hidden="true" /> {m.rescheduleOf}{' '}
          <Link to={`/piani/${request.rescheduleOf}`}>{request.rescheduleOf}</Link> {m.after}{' '}
          {eventText(request, resources.data)}.{' '}
          {request.status === 'FAILED' ? m.failedKeeps : m.approveReplaces}
        </p>
      )}

      {request.status !== 'COMPLETED' && <PipelineSteps steps={steps(request)} label={m.phases} />}
      {/* Annuncia ai lettori di schermo la fase in corso e la fine del calcolo */}
      <p className="visually-hidden" role="status" aria-live="polite">
        {request.status === 'PENDING' && request.stage
          ? m[STAGE_TEXT[request.stage]]
          : request.status === 'COMPLETED'
            ? m.ready
            : ''}
      </p>

      {request.status === 'PENDING' && (
        <div className={styles.planGrid} aria-hidden="true">
          {[0, 1, 2].map((i) => (
            <Skeleton key={i} height="360px" borderRadius="12px" />
          ))}
        </div>
      )}

      {request.status === 'FAILED' && <FailureCard request={request} />}

      {request.status === 'COMPLETED' && (
        <>
          <div className={styles.planGrid}>
            {request.plans.map((p) => (
              <PlanCard
                key={p.id}
                plan={p}
                // Dopo una scelta si evidenzia il piano approvato, non più il consigliato
                recommended={!approvedPlan && p.id === request.recommendedPlanId}
              />
            ))}
          </div>
          {recommended?.kpis && request.baselines?.length ? (
            <BaselineComparison recommended={recommended} baselines={request.baselines} />
          ) : null}
        </>
      )}
    </>
  )
}

/** Perché la richiesta non ha prodotto piani e cosa si può cambiare per riprovare */
function FailureCard({ request }: { request: PlanRequest }) {
  const { causes, notes } = failureReasons(request.error)
  const openEnded = request.event?.type === 'RESOURCE_DOWN' && !request.event.to
  const m = useMessages(plansMessages)
  return (
    <Card title={m.whyNoPlans}>
      <ul className={styles.reasons} role="alert">
        {causes.map((c) => (
          <li key={c}>{c}</li>
        ))}
      </ul>
      {openEnded && <p className={styles.muted}>{m.openEnded}</p>}
      {notes.length > 0 && <p className={styles.muted}>{m.also(notes.join('; '))}</p>}
      <p className={styles.muted}>
        {request.rescheduleOf ? (
          <Link
            to={`/piani/${request.rescheduleOf}/ripianifica`}
            state={{ retry: request.event } satisfies RescheduleRetryState}
          >
            {m.changeReschedule}
          </Link>
        ) : (
          <>
            {m.retryFrom} <Link to="/pianifica">{m.newPlan}</Link>.
          </>
        )}
      </p>
    </Card>
  )
}
