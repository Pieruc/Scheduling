import { confirmDialog } from 'primereact/confirmdialog'
import { Skeleton } from 'primereact/skeleton'
import { ApiError, errorMessage } from '@/api/errors'
import type { ExecutionEvent, OperatorActivity, OperatorDay } from '@/api/types/execution'
import { useToast } from '@/app/toast/toastContext'
import { Card } from '@/components/Card'
import { ErrorState } from '@/components/ErrorState'
import { PageHeader } from '@/components/PageHeader'
import { useNow } from '@/lib/useNow'
import { CurrentActivity, DoneActivity, NextActivity } from './components/ActivityItems'
import { IncidentForm } from './components/IncidentForm'
import { useExecution, useOperatorDay } from './hooks'
import { common } from '@/i18n/common'
import { msg, perLang, useMessages } from '@/i18n/core'
import { executionMessages } from './messages'
import { formatWorked, workedMinutes } from './time'
import styles from './components/operator.module.css'

const longDate = perLang(
  (locale) => new Intl.DateTimeFormat(locale, { weekday: 'long', day: 'numeric', month: 'long' }),
)

/** "Thursday 19 November · shift 8:00–12:00 / 13:00–17:00" (it: "Giovedì 19 novembre · turno …") */
function daySubtitle(day: OperatorDay) {
  const date = longDate().format(new Date(`${day.date}T12:00:00`))
  const shifts = day.shifts.map((s) => `${s.start.replace(/^0/, '')}–${s.end}`).join(' / ')
  return msg(executionMessages).shift(`${date.charAt(0).toUpperCase()}${date.slice(1)}`, shifts)
}

const DONE_TOAST = {
  START: 'started',
  PAUSE: 'paused',
  RESUME: 'resumed',
  END: 'ended',
} as const satisfies Record<ExecutionEvent, string>

/** Mockup v2, schermata 6: /operatore */
export function OperatorTodayPage() {
  const { data: day, isPending, isError, error, refetch } = useOperatorDay()
  const execution = useExecution()
  const toast = useToast()
  const now = useNow()
  const m = useMessages(executionMessages)
  const c = useMessages(common)

  const sendingFor = (a: OperatorActivity): ExecutionEvent | null =>
    execution.isPending && execution.variables?.activityId === a.activityId
      ? execution.variables.event
      : null

  const send = (a: OperatorActivity, event: ExecutionEvent) => {
    const go = () =>
      execution.mutate(
        {
          planId: a.planId,
          activityId: a.activityId,
          resourceIds: [a.resourceId],
          event,
          timestamp: new Date().toISOString(),
        },
        {
          onSuccess: () =>
            toast.success(
              msg(executionMessages)[DONE_TOAST[event]],
              `${a.orderId} · ${a.activityName}`,
            ),
          onError: (e) => {
            toast.error(msg(executionMessages).operationFailed, errorMessage(e))
            // 409: lo stato sul server è diverso da quello mostrato, si ricarica
            if (e instanceof ApiError && e.status === 409) void refetch()
          },
        },
      )
    if (event !== 'END') return go()
    confirmDialog({
      header: m.endTitle(`${a.orderId} · ${a.activityName}`),
      message: m.endText(formatWorked(workedMinutes(a, Date.now()))),
      icon: 'pi pi-check-circle',
      acceptLabel: m.end,
      rejectLabel: c.cancel,
      accept: go,
    })
  }

  if (isPending) {
    return (
      <>
        <PageHeader title={m.title} />
        <Skeleton height="220px" />
        <Skeleton height="160px" />
      </>
    )
  }
  if (isError) {
    return (
      <>
        <PageHeader title={m.title} />
        <ErrorState error={error} onRetry={() => refetch()} />
      </>
    )
  }

  // Prima quella che sta lavorando, poi quelle in pausa
  const current = [
    ...day.activities.filter((a) => a.state === 'IN_PROGRESS'),
    ...day.activities.filter((a) => a.state === 'PAUSED'),
  ]
  const running = day.activities.find((a) => a.state === 'IN_PROGRESS')
  const next = day.activities.filter((a) => a.state === 'TODO')
  const done = day.activities.filter((a) => a.state === 'DONE')

  return (
    <>
      <PageHeader title={m.title} subtitle={daySubtitle(day)} />

      <div className={styles.layout}>
        <div className={styles.column}>
          <Card title={m.inProgress}>
            {current.length === 0 ? (
              <p className={styles.muted}>{m.noneInProgress}</p>
            ) : (
              current.map((a) => (
                <CurrentActivity
                  key={a.activityId}
                  activity={a}
                  now={now}
                  blocked={Boolean(running) && running !== a}
                  sending={sendingFor(a)}
                  busy={execution.isPending}
                  onSend={send}
                />
              ))
            )}
          </Card>

          <Card title={m.next}>
            {running && next.length > 0 && <p className={styles.muted}>{m.pauseFirst}</p>}
            {next.length === 0 ? (
              <p className={styles.muted}>{m.noMore}</p>
            ) : (
              <ul className={styles.list}>
                {next.map((a) => (
                  <NextActivity
                    key={a.activityId}
                    activity={a}
                    blocked={Boolean(running)}
                    sending={sendingFor(a)}
                    busy={execution.isPending}
                    onSend={send}
                  />
                ))}
              </ul>
            )}
          </Card>

          {done.length > 0 && (
            <Card title={m.doneToday}>
              <ul className={styles.list}>
                {done.map((a) => (
                  <DoneActivity key={a.activityId} activity={a} />
                ))}
              </ul>
            </Card>
          )}
        </div>

        <div className={styles.column}>
          <IncidentForm day={day} current={running ?? current[0]} />
          <p className={styles.footnote}>{m.footnote}</p>
        </div>
      </div>
    </>
  )
}
