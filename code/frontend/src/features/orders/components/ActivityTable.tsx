import { Button } from 'primereact/button'
import { Column } from 'primereact/column'
import { DataTable } from 'primereact/datatable'
import { MultiSelect } from 'primereact/multiselect'
import { useMemo } from 'react'
import type { Activity, Precedence } from '@/api/types/orders'
import { useMessages } from '@/i18n/core'
import { formatHours } from '@/lib/format'
import { ordersMessages } from '../messages'
import styles from './orders.module.css'

type ActivityTableProps = {
  activities: Activity[]
  precedences: Precedence[]
  resourceName: (id: string) => string
  skillName: (code: string) => string
  /** Come nel grafo: restituisce il motivo del rifiuto oppure null */
  onAdd: (from: string, to: string) => string | null
  onRemove: (from: string, to: string) => void
  onRejected: (reason: string) => void
  /** Se presente, ogni riga ha il pulsante "Modifica" */
  onEdit?: (activityId: string) => void
}

/** Riga già pronta da mostrare: tutto il testo è calcolato prima. */
type Row = {
  id: string
  name: string
  skills: string[]
  resources: string
  duration: string | null
  predecessors: string[]
}

/** Durata: un valore, un intervallo tra i modi, oppure null se manca (la stima l'AI). */
function durationText(a: Activity) {
  const known = a.modes.flatMap((m) => (m.durationMin === null ? [] : [m.durationMin]))
  if (known.length === 0) return null
  const min = Math.min(...known)
  const max = Math.max(...known)
  return min === max ? formatHours(min) : `${formatHours(min)} – ${formatHours(max)}`
}

/**
 * Tabella delle attività. La colonna "Dopo" modifica le precedenze come il grafo:
 * è l'alternativa da tastiera (e da telefono) al trascinamento.
 */
export function ActivityTable(props: ActivityTableProps) {
  const { activities, precedences, resourceName, skillName, onAdd, onRemove, onRejected, onEdit } =
    props
  const m = useMessages(ordersMessages)

  // Nuovo array a ogni cambio di dati: PrimeReact ridisegna le righe solo se cambia `value`.
  const rows: Row[] = useMemo(
    () =>
      activities.map((a) => {
        const durations = new Set(a.modes.map((m) => m.durationMin))
        return {
          id: a.id,
          name: a.name,
          skills: a.requiredSkills.map(skillName),
          resources: a.modes
            .map((m) => {
              const names = m.resourceIds.map(resourceName).join(' + ')
              // La durata per risorsa serve solo se cambia da un modo all'altro
              return durations.size > 1 && m.durationMin !== null
                ? `${names} (${formatHours(m.durationMin)})`
                : names
            })
            .join(', '),
          duration: durationText(a),
          predecessors: precedences.filter((p) => p.to === a.id).map((p) => p.from),
        }
      }),
    [activities, precedences, resourceName, skillName],
  )

  const changePredecessors = (row: Row, next: string[]) => {
    row.predecessors.filter((p) => !next.includes(p)).forEach((p) => onRemove(p, row.id))
    for (const p of next.filter((x) => !row.predecessors.includes(x))) {
      const problem = onAdd(p, row.id)
      if (problem) onRejected(problem)
    }
  }

  return (
    <DataTable
      value={rows}
      dataKey="id"
      size="small"
      responsiveLayout="stack"
      breakpoint="768px"
      className={styles.activityTable}
      aria-label={m.tableLabel}
    >
      <Column field="name" header={m.activity} />
      <Column
        header={m.skill}
        body={(r: Row) =>
          r.skills.map((s) => (
            <span key={s} className={styles.chip}>
              {s}
            </span>
          ))
        }
      />
      <Column field="resources" header={m.allowedResources} />
      <Column
        header={m.duration}
        body={(r: Row) => r.duration ?? <span className={styles.estimate}>{m.toEstimateAi}</span>}
      />
      <Column
        header={m.after}
        body={(r: Row) => (
          <MultiSelect
            value={r.predecessors}
            options={activities.filter((x) => x.id !== r.id)}
            optionLabel="name"
            optionValue="id"
            onChange={(e) => changePredecessors(r, e.value as string[])}
            placeholder={m.none}
            display="comma"
            maxSelectedLabels={2}
            selectedItemsLabel={m.nActivities}
            className={styles.afterSelect}
            aria-label={m.mustFinishBefore(r.name)}
          />
        )}
      />
      {onEdit && (
        <Column
          header={<span className="visually-hidden">{m.actions}</span>}
          body={(r: Row) => (
            <Button
              type="button"
              icon="pi pi-pencil"
              text
              aria-label={m.edit(r.name)}
              onClick={() => onEdit(r.id)}
              className={styles.editButton}
            />
          )}
        />
      )}
    </DataTable>
  )
}
