import { Button } from 'primereact/button'
import { useEffect, useRef } from 'react'
import { Link } from 'react-router'
import type { AuditRecord } from '@/api/types/audit'
import { useToast } from '@/app/toast/toastContext'
import { Card } from '@/components/Card'
import { actionInfo, engineText } from '../format'
import { msg, perLang, useMessages } from '@/i18n/core'
import { auditMessages } from '../messages'
import styles from './audit.module.css'

const fullDate = perLang(
  (locale) =>
    new Intl.DateTimeFormat(locale, {
      day: 'numeric',
      month: 'long',
      year: 'numeric',
      hour: 'numeric',
      minute: '2-digit',
      second: '2-digit',
    }),
)

function Hash({ label, value }: { label: string; value: string | null }) {
  const toast = useToast()
  const m = useMessages(auditMessages)
  if (!value) return null
  const copy = () =>
    navigator.clipboard
      .writeText(value)
      .then(() => toast.success(msg(auditMessages).copied(label)))
      .catch(() => toast.error(msg(auditMessages).copyFailed, msg(auditMessages).copyByHand))
  return (
    <>
      <dt>{label}</dt>
      <dd className={styles.hashRow}>
        <span className={`mono ${styles.hash}`}>{value}</span>
        <Button
          icon="pi pi-copy"
          text
          rounded
          aria-label={m.copy(label.toLowerCase())}
          onClick={copy}
          className={styles.copy}
        />
      </dd>
    </>
  )
}

type AuditDetailProps = { record: AuditRecord; onClose: () => void }

/** Pannello con tutti i campi di un record */
export function AuditDetail({ record: r, onClose }: AuditDetailProps) {
  const m = useMessages(auditMessages)
  const action = actionInfo(r)
  const d = r.details ?? {}
  const headingRef = useRef<HTMLHeadingElement>(null)

  // Aperto un record, il fuoco va sul titolo del pannello (utile quando è sotto la tabella)
  useEffect(() => {
    headingRef.current?.focus()
  }, [r.id])

  return (
    <Card className={styles.detail}>
      <div className={styles.detailHead}>
        <div>
          <p className={`mono ${styles.recordId}`}>{m.record(r.id)}</p>
          <h2 ref={headingRef} tabIndex={-1} className={styles.detailTitle}>
            {action.label} · {r.planId}
          </h2>
        </div>
        <Button icon="pi pi-times" text rounded aria-label={m.closeDetail} onClick={onClose} />
      </div>

      <dl className={styles.fields}>
        <dt>{m.when}</dt>
        <dd>{fullDate().format(new Date(r.timestamp))}</dd>
        <dt>{m.user}</dt>
        <dd>{r.user === 'system' ? m.systemAuto : r.user}</dd>
        <dt>{m.plan}</dt>
        <dd className="mono">
          {d.planIds && d.planIds.length > 1 ? d.planIds.join(', ') : r.planId}
          {d.newPlanId && <> → {d.newPlanId}</>}
        </dd>
        <dt>{m.engine}</dt>
        <dd>{engineText(r)}</dd>
        {r.modelVersion && (
          <>
            <dt>{m.model}</dt>
            <dd className="mono">{r.modelVersion}</dd>
          </>
        )}
        {d.trigger && r.action === 'FALLBACK_USED' && (
          <>
            <dt>{m.cause}</dt>
            <dd>{d.trigger}</dd>
          </>
        )}
        {d.reason && (
          <>
            <dt>{m.reason}</dt>
            <dd>{d.reason}</dd>
          </>
        )}
        {d.changes && d.changes.length > 0 && (
          <>
            <dt>{m.changes}</dt>
            <dd>
              <ul className={styles.changes}>
                {d.changes.map((c) => (
                  <li key={c}>{c}</li>
                ))}
              </ul>
            </dd>
          </>
        )}
        <Hash label={m.inputHash} value={r.inputHash} />
        <Hash label={m.outputHash} value={r.outputHash} />
      </dl>

      <p className={styles.repro}>{m.repro}</p>

      {/* Senza hash di output non è stato prodotto nessun piano da aprire */}
      {(r.outputHash || d.newPlanId) && (
        <Link
          to={`/piani/${d.newPlanId ?? r.planId}`}
          className={`p-button p-button-outlined ${styles.open}`}
        >
          <i className="pi pi-chart-bar" aria-hidden="true" />
          {m.openPlan(d.newPlanId ?? r.planId)}
        </Link>
      )}
    </Card>
  )
}
