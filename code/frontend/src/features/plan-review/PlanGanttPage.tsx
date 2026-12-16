import { Button } from 'primereact/button'
import { confirmDialog } from 'primereact/confirmdialog'
import { InputTextarea } from 'primereact/inputtextarea'
import { SelectButton } from 'primereact/selectbutton'
import { Skeleton } from 'primereact/skeleton'
import { useEffect, useMemo, useRef, useState } from 'react'
import { Link, useBlocker, useNavigate, useParams } from 'react-router'
import { ApiError, errorMessage } from '@/api/errors'
import type { GanttView, PlanChange } from '@/api/types/plans'
import { useToast } from '@/app/toast/toastContext'
import { Card } from '@/components/Card'
import { ErrorState } from '@/components/ErrorState'
import { FormField } from '@/components/FormField'
import { KpiCard } from '@/components/KpiCard'
import { PageHeader } from '@/components/PageHeader'
import { useCan } from '@/features/auth/authContext'
import { useAlerts } from '@/features/dashboard/hooks'
import { rescheduleHref } from './rescheduleLink'
import { StatusTag } from '@/components/StatusTag'
import { formatEuro, formatHours, formatPercent, formatWorkDuration } from '@/lib/format'
import { solverLabel, VARIANT_INFO, VARIANT_LABEL, type Tone } from '@/lib/labels'
import { applyChange, makespan, moveProblem, totalTardiness } from '@/lib/schedule'
import { ActivityPanel } from './components/ActivityPanel'
import { GanttChart } from './components/GanttChart'
import { common } from '@/i18n/common'
import { msg, useMessages } from '@/i18n/core'
import { useDecision, usePlanGantt } from './hooks'
import { reviewMessages } from './messages'
import ganttStyles from './components/gantt.module.css'
import styles from './components/review.module.css'

const STATUS = {
  PENDING: { label: 'statusPending', tone: 'grey' },
  PROPOSED: { label: 'statusProposed', tone: 'blue' },
  APPROVED: { label: 'statusApproved', tone: 'green' },
  REJECTED: { label: 'statusRejected', tone: 'red' },
  SUPERSEDED: { label: 'statusSuperseded', tone: 'grey' },
  FAILED: { label: 'statusFailed', tone: 'red' },
} as const satisfies Record<GanttView['status'], { label: string; tone: Tone }>

/** Mockup v2, schermata 5: /piani/:planId */
export function PlanGanttPage() {
  const { planId } = useParams()
  const gantt = usePlanGantt(planId)
  const m = useMessages(reviewMessages)

  if (gantt.isPending) return <Skeleton height="520px" />
  if (gantt.isError) {
    return (
      <>
        <PageHeader title={m.plan} />
        <ErrorState error={gantt.error} onRetry={() => gantt.refetch()} />
      </>
    )
  }
  // key: cambiando piano (o versione) la revisione riparte dai suoi dati
  return <Review key={gantt.data.planId} view={gantt.data} />
}

function Review({ view }: { view: GanttView }) {
  const canPlan = useCan('plan')
  const m = useMessages(reviewMessages)
  const c = useMessages(common)
  // Se c'è una segnalazione aperta su questo piano, "Ripianifica" parte da quella
  const { data: alerts } = useAlerts()
  const openIncident = alerts?.find(
    (a) => a.type === 'INCIDENT' && a.event && a.link?.planId === view.planId,
  )
  const navigate = useNavigate()
  const toast = useToast()
  const decision = useDecision(view.planId)
  const [bars, setBars] = useState(view.bars)
  const [changes, setChanges] = useState<Map<string, PlanChange>>(new Map())
  const [selectedId, setSelectedId] = useState<string | null>(null)
  const [message, setMessage] = useState<{ text: string; error: boolean } | null>(null)
  const [reason, setReason] = useState('')
  const [reasonError, setReasonError] = useState<string>()
  const [zoom, setZoom] = useState<'detail' | 'fit'>('detail')
  // true quando si esce di proposito (dopo un salvataggio): la protezione non deve scattare
  const leaving = useRef(false)

  const editable = view.status === 'PROPOSED'
  const dirty = changes.size > 0
  const variant = view.variant ?? 'BALANCED'
  const title = m.title(VARIANT_INFO[variant].letter, VARIANT_LABEL[variant])
  const status = { label: m[STATUS[view.status].label], tone: STATUS[view.status].tone }

  // Un colore per commessa, nello stesso ordine in tutto il piano
  const orderIds = useMemo(() => [...new Set(view.bars.map((b) => b.orderId))], [view.bars])
  const colorOf = (orderId: string) => `var(--fs-job-${(orderIds.indexOf(orderId) % 4) + 1})`

  const onMove = (change: PlanChange) => {
    const problem = moveProblem(view, bars, change)
    if (problem) {
      setMessage({ text: problem, error: true })
      return problem
    }
    setBars((current) => applyChange(current, change))
    setChanges((current) => new Map(current).set(change.activityId, change))
    setMessage({ text: msg(reviewMessages).moveApplied, error: false })
    return null
  }

  const resetChanges = () => {
    setBars(view.bars)
    setChanges(new Map())
    setMessage(null)
    setReasonError(undefined)
  }

  const handleError = (error: unknown) => {
    if (error instanceof ApiError && error.status === 422) {
      const onReason = error.errors.find((e) => e.path === 'reason')
      if (onReason) return setReasonError(onReason.message)
    }
    toast.error(msg(reviewMessages).operationFailed, errorMessage(error))
  }

  const needReason = () => {
    if (reason.trim()) return false
    setReasonError(m.reasonRequired)
    document.getElementById('decision-reason')?.focus()
    return true
  }

  const approve = () =>
    confirmDialog({
      header: m.approveTitle(title),
      message: m.approveText,
      icon: 'pi pi-check-circle',
      acceptLabel: m.approve,
      rejectLabel: c.cancel,
      accept: () =>
        decision.mutate(
          { decision: 'APPROVE' },
          {
            onSuccess: () => toast.success(msg(reviewMessages).approved, title),
            onError: handleError,
          },
        ),
    })

  const saveVersion = () => {
    if (needReason()) return
    decision.mutate(
      { decision: 'MODIFY', reason, changes: [...changes.values()] },
      {
        onSuccess: ({ planId }) => {
          toast.success(
            msg(reviewMessages).versionCreated,
            msg(reviewMessages).versionCreatedText(planId),
          )
          leaving.current = true
          navigate(`/piani/${planId}`, { replace: true })
        },
        onError: handleError,
      },
    )
  }

  const reject = () => {
    if (needReason()) return
    confirmDialog({
      header: m.rejectTitle(title),
      message: m.rejectText,
      icon: 'pi pi-times-circle',
      acceptLabel: m.reject,
      rejectLabel: c.cancel,
      acceptClassName: 'p-button-danger',
      defaultFocus: 'reject',
      accept: () =>
        decision.mutate(
          { decision: 'REJECT', reason },
          {
            onSuccess: () => toast.success(msg(reviewMessages).rejected, title),
            onError: handleError,
          },
        ),
    })
  }

  // Modifiche non salvate: conferma prima di cambiare pagina o chiudere la scheda
  const blocker = useBlocker(
    ({ currentLocation, nextLocation }) =>
      !leaving.current && dirty && currentLocation.pathname !== nextLocation.pathname,
  )
  useEffect(() => {
    if (blocker.state !== 'blocked') return
    confirmDialog({
      header: m.leaveTitle,
      message: m.leaveText,
      icon: 'pi pi-exclamation-triangle',
      acceptLabel: m.leave,
      rejectLabel: m.stay,
      acceptClassName: 'p-button-danger',
      defaultFocus: 'reject',
      accept: () => blocker.proceed(),
      reject: () => blocker.reset(),
      onHide: () => blocker.state === 'blocked' && blocker.reset(),
    })
  }, [blocker, m])
  useEffect(() => {
    if (!dirty) return
    const onBeforeUnload = (e: BeforeUnloadEvent) => e.preventDefault()
    window.addEventListener('beforeunload', onBeforeUnload)
    return () => window.removeEventListener('beforeunload', onBeforeUnload)
  }, [dirty])

  const span = makespan(bars)
  const tardiness = totalTardiness(view, bars)
  const recalculated = dirty ? m.recalculated : ''

  return (
    <>
      <nav aria-label={m.breadcrumb} className={styles.crumb}>
        <Link to="/piani">{m.plans}</Link> ›{' '}
        <Link to={`/piani/richieste/${view.requestId}`}>{m.request(view.requestId)}</Link> ›{' '}
        {view.planId}
      </nav>
      <PageHeader
        title={title}
        actions={
          <>
            <StatusTag label={status.label} tone={status.tone} />
            {/* Il piano in esecuzione si ripianifica dopo un imprevisto */}
            {view.status === 'APPROVED' && canPlan && (
              <Link
                to={rescheduleHref(view.planId, openIncident?.id)}
                className={`p-button p-button-outlined ${styles.rescheduleLink}`}
              >
                <i className="pi pi-refresh" aria-hidden="true" />
                {m.reschedule}
              </Link>
            )}
          </>
        }
      />
      <div className={styles.tags}>
        <StatusTag
          label={`${m.generatedBy(solverLabel(view.solver, view.modelVersion))}${view.confidence ? m.confidence(formatPercent(view.confidence)) : ''}`}
          tone="blue"
        />
        {view.manualChanges + changes.size > 0 && (
          <StatusTag label={m.manualChanges(view.manualChanges + changes.size)} tone="amber" />
        )}
      </div>

      <section aria-label={m.indicators} className={styles.kpis}>
        <KpiCard label={`${m.totalDuration}${recalculated}`} value={formatWorkDuration(span)} />
        <KpiCard
          label={`${m.totalDelay}${recalculated}`}
          value={formatHours(tardiness)}
          note={tardiness > 0 ? m.pastDue : m.onTime}
          noteTone={tardiness > 0 ? 'bad' : 'good'}
        />
        <KpiCard label={m.overtime} value={formatHours(view.kpis.overtimeMin)} />
        <KpiCard label={m.estimatedCost} value={formatEuro(view.kpis.estimatedCost)} />
      </section>

      {!editable && (
        <p className={styles.readOnly} role="note">
          <i className="pi pi-lock" aria-hidden="true" /> {m.readOnly(status.label.toLowerCase())}
        </p>
      )}

      {message && (
        <p
          className={`${styles.message} ${message.error ? styles.messageError : styles.messageOk}`}
          role={message.error ? 'alert' : 'status'}
        >
          {message.error && <strong>{m.invalidMove}</strong>}
          {message.text}
          {message.error && m.barBack}
        </p>
      )}

      <div className={styles.layout}>
        <Card className={styles.chartCard}>
          <div className={styles.chartTools}>
            <SelectButton
              value={zoom}
              options={[
                { value: 'detail', label: m.detail },
                { value: 'fit', label: m.wholePeriod },
              ]}
              onChange={(e) => e.value && setZoom(e.value)}
              allowEmpty={false}
              aria-label={m.zoom}
            />
          </div>
          <GanttChart
            pxPerHour={zoom === 'detail' ? 40 : undefined}
            view={view}
            bars={bars}
            selectedId={selectedId}
            editable={editable}
            colorOf={colorOf}
            onSelect={setSelectedId}
            onMove={onMove}
          />
          <ul className={ganttStyles.legend} aria-label={m.legend}>
            {orderIds.map((id) => (
              <li key={id}>
                <span className={ganttStyles.swatch} style={{ background: colorOf(id) }} />
                {id}
              </li>
            ))}
            <li>
              <span className={`${ganttStyles.swatch} ${ganttStyles.swatchBlocked}`} />
              {m.unavailable}
            </li>
            <li>
              <span className={`${ganttStyles.swatch} ${ganttStyles.swatchEstimated}`} />
              {m.aiDuration}
            </li>
            {editable && <li>{m.dragHint}</li>}
          </ul>
        </Card>

        <div className={styles.side}>
          <ActivityPanel
            view={view}
            bar={bars.find((b) => b.activityId === selectedId)}
            editable={editable}
            onMove={onMove}
          />

          {editable && (
            <Card title={m.decision}>
              <FormField
                id="decision-reason"
                label={dirty ? m.reasonChanges : m.reasonReject}
                hint={m.reasonHint}
                error={reasonError}
              >
                {(aria) => (
                  <InputTextarea
                    {...aria}
                    value={reason}
                    onChange={(e) => {
                      setReason(e.target.value)
                      setReasonError(undefined)
                    }}
                    rows={3}
                    autoResize
                    invalid={aria['aria-invalid']}
                  />
                )}
              </FormField>
              <div className={styles.decisionButtons}>
                {dirty ? (
                  <Button
                    label={m.saveVersion}
                    icon="pi pi-save"
                    loading={decision.isPending}
                    onClick={saveVersion}
                  />
                ) : (
                  <Button
                    label={m.approve}
                    icon="pi pi-check"
                    severity="success"
                    loading={decision.isPending}
                    onClick={approve}
                  />
                )}
                <Button
                  label={m.reject}
                  severity="danger"
                  outlined
                  disabled={decision.isPending}
                  onClick={reject}
                />
                {dirty && <Button label={m.discardChanges} text onClick={resetChanges} />}
              </div>
            </Card>
          )}
        </div>
      </div>
    </>
  )
}
