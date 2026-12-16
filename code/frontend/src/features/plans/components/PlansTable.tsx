import { Link } from 'react-router'
import type { PlanRequest, PlanSummary } from '@/api/types/plans'
import { StatusTag } from '@/components/StatusTag'
import {
  formatDateTime,
  formatEuro,
  formatHours,
  formatShortDate,
  formatWorkDuration,
} from '@/lib/format'
import { PLAN_STATUS, requestStatus, solverLabel, VARIANT_INFO, VARIANT_LABEL } from '@/lib/labels'
import { useResources } from '@/features/configuration/hooks'
import { failureReasons, requestTitle } from '../requestText'
import { msg, useLang, useMessages } from '@/i18n/core'
import { plansMessages } from '../messages'
import styles from './plansList.module.css'

/** "C-101, C-102" oppure "C-101 … C-104 · 4 commesse" */
function ordersText(ids: string[]) {
  if (ids.length <= 2) return ids.join(', ')
  return msg(plansMessages).ordersText(ids[0], ids[ids.length - 1], ids.length)
}

function planName(plan: PlanSummary) {
  if (!plan.variant) return msg(plansMessages).fallbackPlan
  return `${VARIANT_INFO[plan.variant].letter} · ${VARIANT_LABEL[plan.variant]}`
}

/** Prima riga di ogni gruppo: di che richiesta si tratta e dove andare */
function RequestHeader({ request }: { request: PlanRequest }) {
  const m = useMessages(plansMessages)
  const status = requestStatus(request)
  const resources = useResources()
  const title = requestTitle(request, resources.data)
  const toRequest = `/piani/richieste/${request.id}`
  const link =
    request.status === 'PENDING'
      ? m.followProgress
      : request.plans.length > 1
        ? m.comparePlans
        : null

  return (
    <tr className={styles.requestRow}>
      <th colSpan={7} scope="rowgroup">
        <div className={styles.requestHead}>
          <div className={styles.requestText}>
            <span className={styles.requestTitle}>{title}</span>
            <span className={styles.requestMeta}>
              {formatDateTime(request.createdAt)} · {request.createdBy} · {m.horizon}{' '}
              {formatShortDate(request.horizonStart)} – {formatShortDate(request.horizonEnd)} ·{' '}
              {ordersText(request.orderIds)}
            </span>
          </div>
          <div className={styles.requestSide}>
            <StatusTag label={status.label} tone={status.tone} />
            {link && (
              <Link to={toRequest} className={styles.requestLink} aria-label={`${link}: ${title}`}>
                {link}
                <i className="pi pi-arrow-right" aria-hidden="true" />
              </Link>
            )}
          </div>
        </div>
      </th>
    </tr>
  )
}

function PlanRow({ plan }: { plan: PlanSummary }) {
  const m = useMessages(plansMessages)
  const k = plan.kpis
  const status = PLAN_STATUS[plan.status]
  return (
    <tr className={styles.planRow}>
      <td className={styles.planCell}>
        <span className={styles.planName}>{planName(plan)}</span>
        <span className={`mono ${styles.planId}`}>{plan.id}</span>
      </td>
      <td data-label={m.generatedBy}>{solverLabel(plan.solver, plan.modelVersion)}</td>
      <td data-label={m.duration} className={styles.num}>
        {k ? formatWorkDuration(k.makespanMin) : '—'}
      </td>
      <td data-label={m.delay} className={styles.num}>
        {k ? formatHours(k.totalTardinessMin) : '—'}
      </td>
      <td data-label={m.cost} className={styles.num}>
        {k ? formatEuro(k.estimatedCost) : '—'}
      </td>
      <td className={styles.statusCell}>
        <StatusTag label={status.label} tone={status.tone} />
      </td>
      <td className={styles.actionCell}>
        <Link
          to={`/piani/${plan.id}`}
          className={styles.ganttLink}
          aria-label={m.openPlanGantt(plan.id)}
        >
          <i className="pi pi-chart-bar" aria-hidden="true" />
          Gantt
        </Link>
      </td>
    </tr>
  )
}

/** Una riga al posto dei piani, se la richiesta non ne ha (ancora) */
function MessageRow({ request }: { request: PlanRequest }) {
  const m = useMessages(plansMessages)
  const text =
    request.status === 'PENDING'
      ? m.computing
      : request.status === 'FAILED'
        ? m.noPlansBecause(failureReasons(request.error).causes.join('; '))
        : m.noPlans
  return (
    <tr className={styles.messageRow}>
      <td colSpan={7}>
        {request.status === 'PENDING' && <i className="pi pi-spin pi-spinner" aria-hidden="true" />}
        {text}
      </td>
    </tr>
  )
}

/**
 * Mockup v2, schermata 7: una tabella sola, con un gruppo di righe per richiesta.
 * Sotto i 768px ogni gruppo diventa un riquadro e ogni piano una scheda.
 */
export function PlansTable({ requests }: { requests: PlanRequest[] }) {
  const m = useMessages(plansMessages)
  // Le righe leggono i testi a ogni render: si ridisegnano al cambio di lingua
  useLang()
  return (
    <table className={styles.table}>
      <caption className="visually-hidden">{m.caption}</caption>
      <thead>
        <tr>
          <th scope="col">{m.planCol}</th>
          <th scope="col">{m.generatedBy}</th>
          <th scope="col" className={styles.num}>
            {m.duration}
          </th>
          <th scope="col" className={styles.num}>
            {m.delay}
          </th>
          <th scope="col" className={styles.num}>
            {m.cost}
          </th>
          <th scope="col">{m.status}</th>
          <th scope="col">
            <span className="visually-hidden">{m.actions}</span>
          </th>
        </tr>
      </thead>
      {requests.map((r) => (
        <tbody key={r.id} className={styles.group}>
          <RequestHeader request={r} />
          {r.plans.length > 0 ? (
            r.plans.map((p) => <PlanRow key={p.id} plan={p} />)
          ) : (
            <MessageRow request={r} />
          )}
        </tbody>
      ))}
    </table>
  )
}
