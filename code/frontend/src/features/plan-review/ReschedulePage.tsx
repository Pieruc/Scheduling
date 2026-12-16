import { zodResolver } from '@hookform/resolvers/zod'
import { Button } from 'primereact/button'
import { Calendar } from 'primereact/calendar'
import { Dropdown } from 'primereact/dropdown'
import { InputNumber } from 'primereact/inputnumber'
import { InputTextarea } from 'primereact/inputtextarea'
import { Skeleton } from 'primereact/skeleton'
import { Controller, useForm, useWatch, type FieldPath } from 'react-hook-form'
import { Link, useLocation, useNavigate, useParams, useSearchParams } from 'react-router'
import { z } from 'zod'
import { ApiError, errorMessage } from '@/api/errors'
import type { GanttView, RescheduleEvent } from '@/api/types/plans'
import { useToast } from '@/app/toast/toastContext'
import { Card } from '@/components/Card'
import { ErrorState } from '@/components/ErrorState'
import { FormField } from '@/components/FormField'
import { PageHeader } from '@/components/PageHeader'
import { formatTime } from '@/lib/format'
import { VARIANT_LABEL } from '@/lib/labels'
import { useNow } from '@/lib/useNow'
import { useAlerts } from '@/features/dashboard/hooks'
import { IncidentReschedule } from './components/IncidentReschedule'
import { intlLocale, msg, useLang, useMessages, zodMessages } from '@/i18n/core'
import { usePlanGantt, useReschedule } from './hooks'
import { rescheduleMessages } from './rescheduleMessages'
import styles from './components/reschedule.module.css'

const TYPES = [
  { value: 'RESOURCE_DOWN', label: 'machineDown', icon: 'pi-wrench', hint: 'machineDownHint' },
  { value: 'URGENT_ORDER', label: 'urgentOrder', icon: 'pi-bolt', hint: 'urgentOrderHint' },
  { value: 'DELAY', label: 'delay', icon: 'pi-clock', hint: 'delayHint' },
] as const

const t = zodMessages(rescheduleMessages)

const schema = z
  .object({
    type: z.enum(['RESOURCE_DOWN', 'URGENT_ORDER', 'DELAY']),
    resourceId: z.string().nullable(),
    from: z.date().nullable(),
    to: z.date().nullable(),
    orderId: z.string().nullable(),
    dueDate: z.date().nullable(),
    delayHours: z.number().nullable(),
    note: z.string().max(500, t('maxChars')),
  })
  .superRefine((v, ctx) => {
    const m = msg(rescheduleMessages)
    const need = (path: FieldPath<Values>, message: string) =>
      ctx.addIssue({ code: 'custom', path: [path], message })
    if (v.type === 'RESOURCE_DOWN') {
      if (!v.resourceId) need('resourceId', m.chooseMachine)
      if (!v.from) need('from', m.sinceWhen)
      if (v.from && v.to && v.to <= v.from) need('to', m.endAfterStart)
    } else {
      if (!v.orderId) need('orderId', m.chooseOrder)
      if (v.type === 'DELAY' && !(v.delayHours && v.delayHours > 0)) {
        need('delayHours', m.delayHours)
      }
    }
  })

type Values = z.infer<typeof schema>

/**
 * Valori iniziali del form manuale: macchina ferma da adesso, oppure l'evento di una
 * ripianificazione non riuscita, da correggere invece che da riscrivere.
 */
function initialValues(retry?: RescheduleEvent): Values {
  const base: Values = {
    type: 'RESOURCE_DOWN',
    resourceId: null,
    from: new Date(),
    to: null,
    orderId: null,
    dueDate: null,
    delayHours: null,
    note: '',
  }
  if (!retry) return base
  if (retry.type === 'RESOURCE_DOWN') {
    return {
      ...base,
      resourceId: retry.resourceId,
      from: new Date(retry.from),
      to: retry.to ? new Date(retry.to) : null,
    }
  }
  if (retry.type === 'URGENT_ORDER') {
    return {
      ...base,
      type: 'URGENT_ORDER',
      orderId: retry.orderId,
      dueDate: retry.dueDate ? new Date(retry.dueDate) : null,
    }
  }
  return { ...base, type: 'DELAY', orderId: retry.orderId, delayHours: retry.delayMin / 60 }
}

/** Stato di navigazione con cui "Cambia i dati della ripianificazione" riapre il form */
export type RescheduleRetryState = { retry?: RescheduleEvent }

function toEvent(v: Values): RescheduleEvent {
  if (v.type === 'RESOURCE_DOWN') {
    return {
      type: 'RESOURCE_DOWN',
      resourceId: v.resourceId!,
      from: v.from!.toISOString(),
      to: v.to?.toISOString() ?? null,
    }
  }
  if (v.type === 'URGENT_ORDER') {
    return { type: 'URGENT_ORDER', orderId: v.orderId!, dueDate: v.dueDate?.toISOString() ?? null }
  }
  return { type: 'DELAY', orderId: v.orderId!, delayMin: Math.round(v.delayHours! * 60) }
}

/**
 * /piani/:planId/ripianifica: ricalcola il piano in esecuzione dopo un imprevisto.
 * Con ?avviso=… il problema è già noto: riepilogo e ricalcolo, nessuna domanda.
 * Senza avviso (dal Gantt) si dice prima cosa è successo.
 */
export function ReschedulePage() {
  const { planId } = useParams()
  const [params] = useSearchParams()
  const alertId = params.get('avviso')
  const retry = (useLocation().state as RescheduleRetryState | null)?.retry
  const { data: view, isPending, isError, error, refetch } = usePlanGantt(planId)
  const alerts = useAlerts()
  const alert = alerts.data?.find((a) => a.id === alertId)
  const m = useMessages(rescheduleMessages)

  const crumb = (
    <nav aria-label={m.breadcrumb} className={styles.crumb}>
      <Link to="/piani">{m.plans}</Link> › <Link to={`/piani/${planId}`}>{planId}</Link> ›{' '}
      {m.reschedule}
    </nav>
  )

  if (isPending || isError || (alertId && alerts.isPending)) {
    return (
      <>
        {crumb}
        <PageHeader title={m.reschedule} />
        {isError ? (
          <ErrorState error={error} onRetry={() => refetch()} />
        ) : (
          <Skeleton height="420px" />
        )}
      </>
    )
  }

  const planName = m.planName(
    view.variant ? VARIANT_LABEL[view.variant].toLowerCase() : null,
    view.planId,
  )

  if (view.status !== 'APPROVED') {
    return (
      <>
        {crumb}
        <PageHeader title={`Ripianifica il ${planName}`} />
        <Card>
          <p className={styles.muted}>
            {m.onlyApproved(view.planId)} <Link to={`/piani/${view.planId}`}>{m.openGantt}</Link>{' '}
            {m.toReview}
          </p>
        </Card>
      </>
    )
  }

  if (alertId && !alert?.event) {
    return (
      <>
        {crumb}
        <PageHeader title={`Ripianifica il ${planName}`} />
        <Card>
          <p className={styles.muted}>
            {m.handled} <Link to="/piani">{m.plans}</Link>
            {m.newProblem} <Link to={`/piani/${view.planId}/ripianifica`}>{m.withoutReport}</Link>.
          </p>
        </Card>
      </>
    )
  }

  return (
    <>
      {crumb}
      <PageHeader
        title={`Ripianifica il ${planName}`}
        subtitle={alert ? m.subtitleAlert : m.subtitleManual}
      />
      {alert?.event ? (
        <IncidentReschedule view={view} alert={{ ...alert, event: alert.event }} />
      ) : (
        <RescheduleForm view={view} retry={retry} />
      )}
    </>
  )
}

function RescheduleForm({ view, retry }: { view: GanttView; retry?: RescheduleEvent }) {
  const navigate = useNavigate()
  const toast = useToast()
  const now = useNow(60_000)
  const reschedule = useReschedule(view.planId)
  const m = useMessages(rescheduleMessages)
  const lang = useLang()
  const {
    control,
    register,
    handleSubmit,
    setError,
    formState: { errors },
  } = useForm<Values>({ resolver: zodResolver(schema), defaultValues: initialValues(retry) })
  const [type, resourceId, orderId] = useWatch({ control, name: ['type', 'resourceId', 'orderId'] })

  const orderIds = [...new Set(view.bars.map((b) => b.orderId))].sort()
  const resourceName = (id: string) => view.resources.find((r) => r.id === id)?.name ?? id
  // Effetto sul piano attuale: quante attività toccano la macchina o la commessa scelta
  const touched =
    type === 'RESOURCE_DOWN'
      ? view.bars.filter((b) => b.resourceId === resourceId)
      : view.bars.filter((b) => b.orderId === orderId)

  const onSubmit = (v: Values) =>
    reschedule.mutate(
      {
        event: toEvent(v),
        freezeBefore: new Date().toISOString(),
        note: v.note.trim() || undefined,
      },
      {
        onSuccess: (res) => {
          toast.success(msg(rescheduleMessages).started, msg(rescheduleMessages).startedManual)
          navigate(`/piani/richieste/${res.id}`)
        },
        onError: (e) => {
          if (e instanceof ApiError && e.status === 422 && e.errors.length) {
            for (const err of e.errors) {
              setError(err.path.replace(/^event\./, '') as FieldPath<Values>, {
                message: err.message,
              })
            }
          } else {
            toast.error(msg(rescheduleMessages).notStarted, errorMessage(e))
          }
        },
      },
    )

  return (
    <form className={styles.layout} onSubmit={handleSubmit(onSubmit)} noValidate>
      <Card title={m.whatHappened}>
        <fieldset className={styles.types}>
          <legend className="visually-hidden">{m.eventType}</legend>
          {TYPES.map((t) => (
            <label key={t.value} className={styles.type}>
              <input type="radio" value={t.value} {...register('type')} />
              <i className={`pi ${t.icon}`} aria-hidden="true" />
              <span>
                <span className={styles.typeLabel}>{m[t.label]}</span>
                <span className={styles.typeHint}>{m[t.hint]}</span>
              </span>
            </label>
          ))}
        </fieldset>

        {type === 'RESOURCE_DOWN' ? (
          <>
            <FormField id="rs-resource" label={m.machine} error={errors.resourceId?.message}>
              {(aria) => (
                <Controller
                  control={control}
                  name="resourceId"
                  render={({ field }) => (
                    <Dropdown
                      inputId={aria.id}
                      focusInputRef={field.ref}
                      value={field.value}
                      options={view.resources}
                      optionLabel="name"
                      optionValue="id"
                      onChange={(e) => field.onChange(e.value)}
                      placeholder={m.choose}
                      invalid={aria['aria-invalid']}
                    />
                  )}
                />
              )}
            </FormField>
            <div className={styles.twoCols}>
              <FormField id="rs-from" label={m.downFrom} error={errors.from?.message}>
                {(aria) => (
                  <Controller
                    control={control}
                    name="from"
                    render={({ field }) => (
                      <Calendar
                        inputId={aria.id}
                        inputRef={field.ref}
                        value={field.value}
                        onChange={(e) => field.onChange(e.value ?? null)}
                        showTime
                        hourFormat="24"
                        dateFormat="D d M"
                        showIcon
                        invalid={aria['aria-invalid']}
                      />
                    )}
                  />
                )}
              </FormField>
              <FormField
                id="rs-to"
                label={m.availableAgain}
                hint={m.availableHint}
                error={errors.to?.message}
              >
                {(aria) => (
                  <Controller
                    control={control}
                    name="to"
                    render={({ field }) => (
                      <Calendar
                        inputId={aria.id}
                        inputRef={field.ref}
                        value={field.value}
                        onChange={(e) => field.onChange(e.value ?? null)}
                        showTime
                        hourFormat="24"
                        dateFormat="D d M"
                        showIcon
                        showButtonBar
                        placeholder={m.unknown}
                        invalid={aria['aria-invalid']}
                        aria-describedby={aria['aria-describedby']}
                      />
                    )}
                  />
                )}
              </FormField>
            </div>
          </>
        ) : (
          <div className={styles.twoCols}>
            <FormField id="rs-order" label={m.order} error={errors.orderId?.message}>
              {(aria) => (
                <Controller
                  control={control}
                  name="orderId"
                  render={({ field }) => (
                    <Dropdown
                      inputId={aria.id}
                      focusInputRef={field.ref}
                      value={field.value}
                      options={orderIds}
                      onChange={(e) => field.onChange(e.value)}
                      placeholder={m.choose}
                      invalid={aria['aria-invalid']}
                    />
                  )}
                />
              )}
            </FormField>
            {type === 'URGENT_ORDER' ? (
              <FormField id="rs-due" label={m.newDue} hint={m.newDueHint}>
                {(aria) => (
                  <Controller
                    control={control}
                    name="dueDate"
                    render={({ field }) => (
                      <Calendar
                        inputId={aria.id}
                        value={field.value}
                        onChange={(e) => field.onChange(e.value ?? null)}
                        dateFormat="D d M yy"
                        showIcon
                        showButtonBar
                        aria-describedby={aria['aria-describedby']}
                      />
                    )}
                  />
                )}
              </FormField>
            ) : (
              <FormField id="rs-delay" label={m.delayHoursLabel} error={errors.delayHours?.message}>
                {(aria) => (
                  <Controller
                    control={control}
                    name="delayHours"
                    render={({ field }) => (
                      <InputNumber
                        inputId={aria.id}
                        inputRef={field.ref}
                        value={field.value}
                        onValueChange={(e) => field.onChange(e.value ?? null)}
                        min={0.25}
                        step={0.5}
                        maxFractionDigits={2}
                        suffix=" h"
                        showButtons
                        locale={intlLocale(lang)}
                        invalid={aria['aria-invalid']}
                      />
                    )}
                  />
                )}
              </FormField>
            )}
          </div>
        )}

        <FormField id="rs-note" label={m.note} error={errors.note?.message}>
          {(aria) => (
            <InputTextarea
              {...aria}
              rows={2}
              autoResize
              placeholder={m.notePlaceholder}
              {...register('note')}
            />
          )}
        </FormField>
      </Card>

      <div className={styles.side}>
        <Card title={m.whatChanges}>
          <p className={styles.text}>
            {touched.length === 0
              ? type === 'RESOURCE_DOWN'
                ? resourceId
                  ? m.noActivityOn(resourceName(resourceId))
                  : m.pickMachine
                : orderId
                  ? m.noActivityOf(orderId)
                  : m.pickOrder
              : type === 'RESOURCE_DOWN'
                ? m.toMove(touched.length, resourceName(resourceId!))
                : m.toReorder(touched.length, orderId!)}
          </p>
          {touched.length > 0 && (
            <ul className={styles.touched}>
              {touched.slice(0, 6).map((b) => (
                <li key={b.activityId}>
                  {b.orderId} · {b.activityName}
                </li>
              ))}
              {touched.length > 6 && <li>{m.andMore(touched.length - 6)}</li>}
            </ul>
          )}
          <p className={styles.muted}>{m.frozen(formatTime(new Date(now).toISOString()))}</p>
        </Card>
        <Button
          type="submit"
          label={m.calculate}
          icon="pi pi-refresh"
          loading={reschedule.isPending}
          className={styles.submit}
        />
      </div>
    </form>
  )
}
