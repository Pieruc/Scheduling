import { Button } from 'primereact/button'
import { InputTextarea } from 'primereact/inputtextarea'
import { useEffect, useRef, useState } from 'react'
import { useSearchParams } from 'react-router'
import { ApiError } from '@/api/errors'
import type { Interpretation } from '@/api/types/plans'
import { Card } from '@/components/Card'
import { ErrorState } from '@/components/ErrorState'
import { FormField } from '@/components/FormField'
import { PageHeader } from '@/components/PageHeader'
import { PipelineSteps, type Step } from '@/components/PipelineSteps'
import { useMessages } from '@/i18n/core'
import { InterpretationForm } from './components/InterpretationForm'
import { useInterpretRequest } from './hooks'
import { planningMessages } from './messages'
import styles from './components/planning.module.css'

/**
 * L'esempio e il testo precompilato restano in italiano in tutte e due le lingue:
 * il lettore delle richieste del backend per ora capisce solo l'italiano.
 */
const EXAMPLE =
  'Pianifica da domani a martedì le commesse C-101, C-102, C-103 e C-104. ' +
  'La C-101 va consegnata entro venerdì. La fresa 2 è ferma giovedì per manutenzione. ' +
  'Se possibile evitiamo gli straordinari.'

/** Testo di partenza quando si arriva da Commesse con ?commesse=C-105,C-106 */
function textFor(ids: string[]): string {
  if (ids.length === 0) return ''
  const list =
    ids.length === 1
      ? `la commessa ${ids[0]}`
      : `le commesse ${ids.slice(0, -1).join(', ')} e ${ids.at(-1)}`
  return `Pianifica da domani ${list}.`
}

/** Mockup v2, schermata 3. */
export function NewPlanPage() {
  const [params] = useSearchParams()
  const fromOrders = (params.get('commesse') ?? '').split(',').filter(Boolean)
  const [text, setText] = useState(() => textFor(fromOrders))
  const interpret = useInterpretRequest()
  const m = useMessages(planningMessages)
  const [result, setResult] = useState<{ text: string; data: Interpretation; n: number } | null>(
    null,
  )
  const [unanswered, setUnanswered] = useState(0)

  const textError =
    interpret.error instanceof ApiError
      ? interpret.error.errors.find((e) => e.path === 'text')?.message
      : undefined

  const onInterpret = () =>
    interpret.mutate(text, {
      onSuccess: (data) => {
        setResult((prev) => ({ text, data, n: (prev?.n ?? 0) + 1 }))
        setUnanswered(data.missingData.length)
      },
    })

  // Arrivando da Commesse la richiesta è già scritta: la si interpreta subito, una volta sola
  const autoStarted = useRef(false)
  useEffect(() => {
    if (fromOrders.length === 0 || autoStarted.current) return
    autoStarted.current = true
    onInterpret()
    // eslint-disable-next-line react-hooks/exhaustive-deps -- solo all'apertura della pagina
  }, [])

  const steps: Step[] = [
    {
      label: '1 · LLM',
      title: result ? m.stepUnderstood : m.stepRead,
      state: result ? 'done' : interpret.isPending ? 'current' : 'todo',
    },
    {
      label: m.stepValidation,
      title: !result ? m.stepCheck : unanswered > 0 ? m.stepMissing(unanswered) : m.stepComplete,
      state: !result ? 'todo' : unanswered > 0 ? 'warn' : 'done',
    },
    { label: '3 · M1', title: m.stepDurations, state: 'todo' },
    { label: '4 · M2', title: m.stepBuild, state: 'todo' },
    { label: m.stepCompare, title: m.stepCompareTitle, state: 'todo' },
  ]

  return (
    <>
      <PageHeader title={m.title} subtitle={m.subtitle} />
      <PipelineSteps steps={steps} label={m.phases} />

      <div className={`${styles.layout} ${result ? styles.twoColumns : ''}`}>
        <Card title={m.yourRequest} className={result ? styles.stickyCard : undefined}>
          <FormField id="plan-text" label={m.requestLabel} error={textError} hint={m.requestHint}>
            {(aria) => (
              <InputTextarea
                {...aria}
                value={text}
                onChange={(e) => setText(e.target.value)}
                rows={6}
                autoResize
                invalid={aria['aria-invalid']}
              />
            )}
          </FormField>
          {interpret.isError && !textError && (
            <ErrorState error={interpret.error} onRetry={onInterpret} />
          )}
          <div className={styles.actions}>
            <Button
              label={result ? m.interpretAgain : m.interpret}
              icon="pi pi-sparkles"
              loading={interpret.isPending}
              disabled={!text.trim()}
              onClick={onInterpret}
            />
            {!text && <Button label={m.useExample} outlined onClick={() => setText(EXAMPLE)} />}
            {text && !interpret.isPending && (
              <Button
                label={m.clear}
                outlined
                onClick={() => {
                  setText('')
                  setResult(null)
                  interpret.reset()
                }}
              />
            )}
          </div>
          {result && text !== result.text && (
            <p className={styles.note} role="status">
              {m.textChanged}
            </p>
          )}
        </Card>

        {!result && (
          <Card title={m.whatYouGet} className={styles.preview}>
            <p className={styles.muted}>{m.whatYouGetIntro}</p>
            <ul className={styles.variants}>
              <li>
                <strong>{m.variantA}</strong>
                {m.variantAText}
              </li>
              <li>
                <strong>{m.variantB}</strong>
                {m.variantBText}
              </li>
              <li>
                <strong>{m.variantC}</strong>
                {m.variantCText}
              </li>
            </ul>
            <p className={styles.muted}>{m.whatYouGetOutro}</p>
          </Card>
        )}

        {result && (
          <InterpretationForm
            // Ogni nuova interpretazione riparte dai suoi valori
            key={result.n}
            text={result.text}
            interpretation={result.data}
            onUnansweredChange={setUnanswered}
          />
        )}
      </div>
    </>
  )
}
