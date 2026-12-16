import { Button } from 'primereact/button'
import { SelectButton } from 'primereact/selectbutton'
import type { GanttBar, GanttView, PlanChange } from '@/api/types/plans'
import { Card } from '@/components/Card'
import { formatHours, formatPercent } from '@/lib/format'
import { workTime } from '@/lib/schedule'
import { useMessages } from '@/i18n/core'
import { reviewMessages } from '../messages'
import styles from './review.module.css'

type ActivityPanelProps = {
  view: GanttView
  bar: GanttBar | undefined
  editable: boolean
  onMove: (change: PlanChange) => string | null
}

const SHIFTS = [
  { label: '−1 h', minutes: -60 },
  { label: '−15 min', minutes: -15 },
  { label: '+15 min', minutes: 15 },
  { label: '+1 h', minutes: 60 },
]

/**
 * Dettaglio dell'attività selezionata. "Sposta su" e "Anticipa / posticipa" fanno le stesse
 * modifiche del trascinamento: è l'alternativa da tastiera.
 */
export function ActivityPanel({ view, bar, editable, onMove }: ActivityPanelProps) {
  const m = useMessages(reviewMessages)
  if (!bar) {
    return (
      <Card title={m.activity}>
        <p className={styles.muted}>
          {m.selectBar}
          {editable ? m.selectBarEdit : '.'}
        </p>
      </Card>
    )
  }

  const resourceName = (id: string) => view.resources.find((r) => r.id === id)?.name ?? id
  const options = Object.keys(bar.durations)
    .filter((id) => view.resources.some((r) => r.id === id))
    .map((id) => ({ value: id, label: resourceName(id) }))

  return (
    <Card title={`${bar.orderId} · ${bar.activityName}`}>
      <dl className={styles.details}>
        <dt>{m.resource}</dt>
        <dd>{resourceName(bar.resourceId)}</dd>
        <dt>{m.start}</dt>
        <dd>{workTime(view, bar.start)}</dd>
        <dt>{m.end}</dt>
        <dd>{workTime(view, bar.end, true)}</dd>
        <dt>{m.declared}</dt>
        <dd>{bar.declaredMin === null ? m.notEntered : formatHours(bar.declaredMin)}</dd>
        {bar.estimate && (
          <>
            <dt>{m.aiEstimate}</dt>
            <dd>
              <strong>{formatHours(bar.estimate.value)}</strong>{' '}
              <span className={styles.muted}>
                ({formatHours(bar.estimate.low)} – {formatHours(bar.estimate.high)},{' '}
                {m.confidenceWord} {formatPercent(bar.estimate.confidence)})
              </span>
            </dd>
          </>
        )}
      </dl>

      {editable && (
        <>
          <div className={styles.control}>
            <span id="move-to" className={styles.controlLabel}>
              {m.moveTo}
            </span>
            <SelectButton
              value={bar.resourceId}
              options={options}
              onChange={(e) =>
                e.value &&
                onMove({ activityId: bar.activityId, resourceId: e.value, start: bar.start })
              }
              allowEmpty={false}
              aria-labelledby="move-to"
              className={styles.resourceChoice}
            />
          </div>
          <div className={styles.control}>
            <span id="shift" className={styles.controlLabel}>
              {m.shift}
            </span>
            <div className={styles.shiftButtons} role="group" aria-labelledby="shift">
              {SHIFTS.map((s) => (
                <Button
                  key={s.label}
                  type="button"
                  label={s.label}
                  outlined
                  size="small"
                  onClick={() =>
                    onMove({
                      activityId: bar.activityId,
                      resourceId: bar.resourceId,
                      start: bar.start + s.minutes,
                    })
                  }
                />
              ))}
            </div>
          </div>
        </>
      )}
    </Card>
  )
}
