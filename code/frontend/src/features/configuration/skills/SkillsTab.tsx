import { useCan } from '@/features/auth/authContext'
import { zodResolver } from '@hookform/resolvers/zod'
import { Button } from 'primereact/button'
import { InputText } from 'primereact/inputtext'
import { Skeleton } from 'primereact/skeleton'
import { useForm, type FieldPath } from 'react-hook-form'
import { z } from 'zod'
import { ApiError, errorMessage } from '@/api/errors'
import { useToast } from '@/app/toast/toastContext'
import { Card } from '@/components/Card'
import { ErrorState } from '@/components/ErrorState'
import { FormField } from '@/components/FormField'
import { common } from '@/i18n/common'
import { msg, useMessages, zodMessages } from '@/i18n/core'
import { useCreateSkill, useResources, useSkills } from '../hooks'
import { configMessages } from '../messages'
import styles from '../config.module.css'
import own from './skills.module.css'

const t = zodMessages(configMessages)

const schema = z.object({
  name: z.string().trim().min(1, t('enterName')),
  code: z
    .string()
    .trim()
    .regex(/^[A-Z][A-Z0-9_]*$/, t('skillCodeFormat')),
})
type Values = z.infer<typeof schema>

/** "Pezzi grandi" -> "PEZZI_GRANDI": il codice proposto finché non lo si scrive a mano */
const codeFrom = (name: string) =>
  name
    .normalize('NFD')
    .replace(/[̀-ͯ]/g, '')
    .trim()
    .toUpperCase()
    .replace(/[^A-Z0-9]+/g, '_')
    .replace(/^_|_$/g, '')

/** Configurazione → Competenze: cosa sa fare ogni risorsa, richiesto dalle attività */
export function SkillsTab() {
  const skills = useSkills()
  const resources = useResources()
  const create = useCreateSkill()
  const canWrite = useCan('configWrite')
  const toast = useToast()
  const m = useMessages(configMessages)
  const c = useMessages(common)
  const {
    register,
    handleSubmit,
    setValue,
    setError,
    reset,
    getFieldState,
    formState: { errors },
  } = useForm<Values>({ resolver: zodResolver(schema), defaultValues: { name: '', code: '' } })

  const onSubmit = (v: Values) => {
    if (skills.data?.some((s) => s.code === v.code)) {
      setError('code', { message: m.skillExists(v.code) }, { shouldFocus: true })
      return
    }
    create.mutate(v, {
      onSuccess: (saved) => {
        toast.success(msg(configMessages).skillAdded, saved.name)
        reset({ name: '', code: '' })
      },
      onError: (error) => {
        if (error instanceof ApiError && error.status === 422 && error.errors.length) {
          for (const e of error.errors)
            setError(e.path as FieldPath<Values>, { message: e.message })
        } else {
          toast.error(msg(configMessages).skillNotAdded, errorMessage(error))
        }
      },
    })
  }

  const holders = (code: string) =>
    resources.data?.filter((r) => r.active && r.skills.includes(code)) ?? []

  return (
    <div className={canWrite ? own.layout : undefined}>
      {canWrite && (
        <Card title={m.newSkill} className={own.formCard}>
          <form className={own.form} onSubmit={handleSubmit(onSubmit)} noValidate>
            <FormField id="skill-name" label={m.name} error={errors.name?.message}>
              {(aria) => (
                <InputText
                  {...aria}
                  invalid={aria['aria-invalid']}
                  placeholder={m.skillNameHint}
                  {...register('name', {
                    // Finché il codice non è stato toccato, lo ricaviamo dal nome
                    onChange: (e) => {
                      if (!getFieldState('code').isDirty) {
                        setValue('code', codeFrom(e.target.value))
                      }
                    },
                  })}
                />
              )}
            </FormField>
            <FormField
              id="skill-code"
              label={m.code}
              hint={m.skillCodeHint}
              error={errors.code?.message}
            >
              {(aria) => (
                <InputText
                  {...aria}
                  invalid={aria['aria-invalid']}
                  className="mono"
                  {...register('code', {
                    onChange: (e) =>
                      setValue('code', e.target.value.toUpperCase(), { shouldDirty: true }),
                  })}
                />
              )}
            </FormField>
            <Button type="submit" label={c.add} icon="pi pi-plus" loading={create.isPending} />
          </form>
        </Card>
      )}

      <Card title={m.skills} className={own.listCard}>
        {skills.isPending && <Skeleton height="240px" />}
        {skills.isError && <ErrorState error={skills.error} onRetry={() => skills.refetch()} />}
        {skills.data && (
          <table className={styles.table}>
            <caption className="visually-hidden">{m.skillsCaption}</caption>
            <thead>
              <tr>
                <th scope="col">{m.skill}</th>
                <th scope="col">{m.holders}</th>
              </tr>
            </thead>
            <tbody>
              {skills.data.map((s) => {
                const list = holders(s.code)
                return (
                  <tr key={s.code}>
                    <th scope="row">
                      <span className={styles.rowTitle}>{s.name}</span>
                      <br />
                      <span className={`mono ${styles.rowCode}`}>{s.code}</span>
                    </th>
                    <td data-label={m.resources}>
                      {!resources.data ? (
                        '…'
                      ) : list.length === 0 ? (
                        <span className={own.warning}>
                          <i className="pi pi-exclamation-triangle" aria-hidden="true" />{' '}
                          {m.noHolders}
                        </span>
                      ) : (
                        list.map((r) => (
                          <span key={r.id} className={styles.chip}>
                            {r.name}
                          </span>
                        ))
                      )}
                    </td>
                  </tr>
                )
              })}
            </tbody>
          </table>
        )}
      </Card>
    </div>
  )
}
