import { useCan } from '@/features/auth/authContext'
import { Button } from 'primereact/button'
import { Column } from 'primereact/column'
import { DataTable } from 'primereact/datatable'
import { IconField } from 'primereact/iconfield'
import { InputIcon } from 'primereact/inputicon'
import { InputText } from 'primereact/inputtext'
import { Skeleton } from 'primereact/skeleton'
import { useMemo, useState } from 'react'
import type { Resource } from '@/api/types/config'
import { Card } from '@/components/Card'
import { ErrorState } from '@/components/ErrorState'
import { StatusTag } from '@/components/StatusTag'
import { formatEuro } from '@/lib/format'
import { intlLocale, msg, useMessages } from '@/i18n/core'
import { RESOURCE_TYPE_LABEL, type Tone } from '@/lib/labels'
import { configMessages } from '../messages'
import { useCalendars, useResources, useSkills } from '../hooks'
import { ResourceForm } from './ResourceForm'
import styles from './resources.module.css'

/** Stato mostrato in tabella: disattivata, indisponibile adesso o nei prossimi 7 giorni, attiva. */
function resourceStatus(r: Resource, now = Date.now()): { label: string; tone: Tone } {
  const m = msg(configMessages)
  if (!r.active) return { label: m.disabled, tone: 'grey' }
  const week = now + 7 * 86_400_000
  const next = r.unavailability
    .filter((u) => new Date(u.to).getTime() > now && new Date(u.from).getTime() < week)
    .sort((a, b) => a.from.localeCompare(b.from))[0]
  if (!next) return { label: m.active, tone: 'green' }
  const running = new Date(next.from).getTime() <= now
  const tone: Tone = /guast|breakdown|fault/i.test(next.reason) ? 'red' : 'amber'
  const when = running
    ? m.now
    : new Date(next.from).toLocaleDateString(intlLocale(), { weekday: 'short', day: 'numeric' })
  return { label: `${next.reason} · ${when}`, tone }
}

/** "Nuova" = form vuoto; un id = risorsa in modifica; null = nessuna selezione */
type Selection = 'new' | string | null

export function ResourcesTab() {
  const resources = useResources()
  const m = useMessages(configMessages)
  const { data: skills = [] } = useSkills()
  const { data: calendars = [] } = useCalendars()
  const [selection, setSelection] = useState<Selection>(null)
  // Il backend accetta modifiche solo dall'amministratore: gli altri vedono in sola lettura
  const canWrite = useCan('configWrite')
  const [search, setSearch] = useState('')

  const skillName = useMemo(() => new Map(skills.map((s) => [s.code, s.name])), [skills])
  const calendarName = useMemo(() => new Map(calendars.map((c) => [c.id, c.name])), [calendars])

  const rows = useMemo(() => {
    const q = search.trim().toLowerCase()
    const list = resources.data ?? []
    return q
      ? list.filter((r) => r.id.toLowerCase().includes(q) || r.name.toLowerCase().includes(q))
      : list
  }, [resources.data, search])

  const selected = resources.data?.find((r) => r.id === selection)
  const formOpen = selection === 'new' || selected !== undefined

  return (
    <div className={`${styles.layout} ${formOpen ? styles.withPanel : ''}`}>
      <Card className={styles.tableCard}>
        <div className={styles.toolbar}>
          <IconField iconPosition="left" className={styles.search}>
            <InputIcon className="pi pi-search" />
            <InputText
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder={m.search}
              aria-label={m.searchLabel}
            />
          </IconField>
          {canWrite && (
            <Button label={m.newResource} icon="pi pi-plus" onClick={() => setSelection('new')} />
          )}
        </div>

        {!formOpen && canWrite && <p className={styles.hint}>{m.pickRow}</p>}
        {resources.isPending && <Skeleton height="320px" />}
        {resources.isError && (
          <ErrorState error={resources.error} onRetry={() => resources.refetch()} />
        )}
        {resources.data && (
          <DataTable
            // Nuova key quando cambiano le colonne: PrimeReact non ridisegna le righe già pronte
            key={formOpen ? 'compact' : 'full'}
            value={rows}
            dataKey="id"
            size="small"
            // Sotto i 768px ogni riga diventa una scheda: niente scorrimento laterale sul telefono
            responsiveLayout="stack"
            breakpoint="768px"
            selectionMode="single"
            selection={selected ?? null}
            onSelectionChange={(e) =>
              canWrite && setSelection((e.value as Resource | null)?.id ?? null)
            }
            metaKeySelection={false}
            rowClassName={(r: Resource) => (r.active ? '' : styles.inactiveRow)}
            emptyMessage={m.noResourceMatch}
            className={styles.table}
            aria-label={m.resourceList}
          >
            <Column
              field="id"
              header={m.code}
              body={(r: Resource) => <span className="mono">{r.id}</span>}
            />
            <Column field="name" header={m.name} />
            {/* Con il pannello aperto Tipo e Calendario si vedono nel form */}
            {!formOpen && (
              <Column header={m.type} body={(r: Resource) => RESOURCE_TYPE_LABEL[r.type]} />
            )}
            <Column
              header={m.skills}
              body={(r: Resource) =>
                r.skills.map((s) => (
                  <span key={s} className={styles.chip}>
                    {skillName.get(s) ?? s}
                  </span>
                ))
              }
            />
            {!formOpen && (
              <Column
                header={m.calendar}
                body={(r: Resource) => calendarName.get(r.calendarId) ?? r.calendarId}
              />
            )}
            <Column
              header={m.costPerHour}
              body={(r: Resource) => (r.costPerHour === null ? '—' : formatEuro(r.costPerHour))}
            />
            <Column
              header={m.status}
              body={(r: Resource) => {
                const s = resourceStatus(r)
                return <StatusTag label={s.label} tone={s.tone} />
              }}
            />
          </DataTable>
        )}
      </Card>

      {formOpen && (
        <aside className={styles.panel} aria-label={m.resourceDetail}>
          <Card>
            <ResourceForm
              // key: cambiando risorsa il form riparte dai suoi valori
              key={selection ?? 'none'}
              resource={selected}
              onSaved={(saved) => setSelection(saved.id)}
              onCancel={() => setSelection(null)}
            />
          </Card>
        </aside>
      )}
    </div>
  )
}
