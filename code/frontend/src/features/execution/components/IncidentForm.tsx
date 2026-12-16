import { zodResolver } from '@hookform/resolvers/zod'
import { Button } from 'primereact/button'
import { Dropdown } from 'primereact/dropdown'
import { InputTextarea } from 'primereact/inputtextarea'
import { Controller, useForm } from 'react-hook-form'
import { z } from 'zod'
import { errorMessage } from '@/api/errors'
import type { IncidentKind, OperatorActivity, OperatorDay } from '@/api/types/execution'
import { useToast } from '@/app/toast/toastContext'
import { Card } from '@/components/Card'
import { FormField } from '@/components/FormField'
import { msg, useMessages, zodMessages } from '@/i18n/core'
import { useIncident } from '../hooks'
import { executionMessages } from '../messages'
import styles from './operator.module.css'

const KINDS = [
  { value: 'BREAKDOWN', label: 'breakdown', icon: 'pi-wrench' },
  { value: 'MISSING_MATERIAL', label: 'missingMaterial', icon: 'pi-box' },
  { value: 'DELAY', label: 'late', icon: 'pi-clock' },
  { value: 'OTHER', label: 'other', icon: 'pi-comment' },
] as const satisfies { value: IncidentKind; label: string; icon: string }[]

const t = zodMessages(executionMessages)

const schema = z
  .object({
    kind: z.enum(['BREAKDOWN', 'MISSING_MATERIAL', 'DELAY', 'OTHER']).nullable(),
    resourceId: z.string().nullable(),
    note: z.string().max(500, t('maxChars')),
  })
  .superRefine((v, ctx) => {
    const m = msg(executionMessages)
    if (!v.kind) ctx.addIssue({ code: 'custom', path: ['kind'], message: m.chooseProblem })
    if (v.kind === 'BREAKDOWN' && !v.resourceId) {
      ctx.addIssue({
        code: 'custom',
        path: ['resourceId'],
        message: m.whichMachine,
      })
    }
    if (v.kind === 'OTHER' && !v.note.trim()) {
      ctx.addIssue({ code: 'custom', path: ['note'], message: m.whatHappenedRequired })
    }
  })

type Values = z.infer<typeof schema>

type IncidentFormProps = {
  day: OperatorDay
  /** Attività in corso: la segnalazione viene collegata a lei e alla sua macchina */
  current: OperatorActivity | undefined
}

/** Mockup v2, schermata 6: "Segnala un problema" */
export function IncidentForm({ day, current }: IncidentFormProps) {
  const toast = useToast()
  const incident = useIncident()
  const m = useMessages(executionMessages)
  const defaults: Values = { kind: null, resourceId: current?.resourceId ?? null, note: '' }
  const {
    control,
    register,
    handleSubmit,
    reset,
    formState: { errors },
  } = useForm<Values>({ resolver: zodResolver(schema), defaultValues: defaults })

  const onSubmit = handleSubmit((v) => {
    incident.mutate(
      {
        kind: v.kind!,
        resourceId: v.resourceId ?? undefined,
        planId: current?.planId,
        activityId: current?.activityId,
        note: v.note.trim() || undefined,
        timestamp: new Date().toISOString(),
      },
      {
        onSuccess: () => {
          toast.success(msg(executionMessages).sent, msg(executionMessages).sentText)
          reset(defaults)
        },
        onError: (e) => toast.error(msg(executionMessages).notSent, errorMessage(e)),
      },
    )
  })

  return (
    <Card title={m.report}>
      <form className={styles.form} onSubmit={onSubmit} noValidate>
        <p className={styles.formIntro}>{m.reportIntro}</p>

        <fieldset
          className={styles.kinds}
          aria-describedby={errors.kind ? 'kind-error' : undefined}
        >
          <legend className={styles.legend}>{m.whatProblem}</legend>
          <div className={styles.kindGrid}>
            {KINDS.map((k) => (
              <label key={k.value} className={styles.kind}>
                <input type="radio" value={k.value} {...register('kind')} />
                <i className={`pi ${k.icon}`} aria-hidden="true" />
                {m[k.label]}
              </label>
            ))}
          </div>
          {errors.kind && (
            <small id="kind-error" className={styles.fieldError}>
              {errors.kind.message}
            </small>
          )}
        </fieldset>

        <FormField
          id="incident-resource"
          label={m.machine}
          hint={m.machineHint}
          error={errors.resourceId?.message}
        >
          {(aria) => (
            <Controller
              control={control}
              name="resourceId"
              render={({ field }) => (
                <Dropdown
                  inputId={aria.id}
                  focusInputRef={field.ref}
                  value={field.value}
                  // Il backend mette fra le risorse anche l'operatore stesso: qui servono le macchine
                  options={day.resources.filter((r) => r.name !== day.operatorName)}
                  optionLabel="name"
                  optionValue="id"
                  onChange={(e) => field.onChange(e.value ?? null)}
                  placeholder={m.noneInParticular}
                  showClear
                  invalid={aria['aria-invalid']}
                  aria-describedby={aria['aria-describedby']}
                  className={styles.fullWidth}
                />
              )}
            />
          )}
        </FormField>

        <FormField
          id="incident-note"
          label={m.whatHappened}
          hint={m.whatHappenedHint}
          error={errors.note?.message}
        >
          {(aria) => (
            <InputTextarea
              {...aria}
              {...register('note')}
              rows={3}
              autoResize
              placeholder={m.notePlaceholder}
              className={styles.fullWidth}
            />
          )}
        </FormField>

        <Button
          type="submit"
          label={m.send}
          icon="pi pi-send"
          severity="danger"
          loading={incident.isPending}
          className={styles.submit}
        />
      </form>
    </Card>
  )
}
