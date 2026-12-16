import { useCan } from '@/features/auth/authContext'
import { Button } from 'primereact/button'
import { Skeleton } from 'primereact/skeleton'
import { useState } from 'react'
import type { Calendar } from '@/api/types/config'
import { Card } from '@/components/Card'
import { ErrorState } from '@/components/ErrorState'
import { intlLocale, perLang, useLang, useMessages } from '@/i18n/core'
import { configMessages } from '../messages'
import { shiftsText } from './weekDays'
import shared from '../resources/resources.module.css'
import { useCalendars, useResources } from '../hooks'
import styles from '../config.module.css'
import { CalendarForm } from './CalendarForm'
import { weeklyHours } from './calendarSchema'

const hours = perLang((locale) => new Intl.NumberFormat(locale, { maximumFractionDigits: 1 }))

/** Configurazione → Calendari: turni e chiusure, usati per le finestre di lavoro delle risorse */
export function CalendarsTab() {
  const calendars = useCalendars()
  const resources = useResources()
  const m = useMessages(configMessages)
  const locale = intlLocale(useLang())
  // null = niente aperto, 'new' = nuovo calendario, altrimenti l'id
  const [selection, setSelectionState] = useState<string | null>(null)
  // Il backend accetta modifiche solo dall'amministratore: gli altri vedono in sola lettura
  const canWrite = useCan('configWrite')
  const setSelection = (id: string | null) => canWrite && setSelectionState(id)

  const usage = (id: string) => resources.data?.filter((r) => r.calendarId === id).length ?? 0
  const selected = calendars.data?.find((c) => c.id === selection)
  const formOpen = selection === 'new' || selected !== undefined

  return (
    <div className={`${shared.layout} ${formOpen ? shared.withPanel : ''}`}>
      <Card className={shared.tableCard}>
        <div className={shared.toolbar}>
          <p className={shared.hint}>{m.calendarsHint}</p>
          {canWrite && (
            <Button label={m.newCalendar} icon="pi pi-plus" onClick={() => setSelection('new')} />
          )}
        </div>
        {calendars.isPending && <Skeleton height="200px" />}
        {calendars.isError && (
          <ErrorState error={calendars.error} onRetry={() => calendars.refetch()} />
        )}
        {calendars.data && (
          <table className={styles.table}>
            <caption className="visually-hidden">{m.calendarsCaption}</caption>
            <thead>
              <tr>
                <th scope="col">{m.calendar}</th>
                <th scope="col">{m.shifts}</th>
                <th scope="col" className={styles.num}>
                  {m.hoursPerWeek}
                </th>
                <th scope="col" className={styles.num}>
                  {m.closures}
                </th>
                <th scope="col" className={styles.num}>
                  {m.resources}
                </th>
              </tr>
            </thead>
            <tbody>
              {calendars.data.map((c: Calendar) => (
                <tr
                  key={c.id}
                  className={c.id === selection ? styles.selected : undefined}
                  onClick={() => setSelection(c.id)}
                >
                  <th scope="row">
                    <button
                      type="button"
                      className={styles.rowButton}
                      aria-pressed={c.id === selection}
                      onClick={(e) => {
                        e.stopPropagation()
                        setSelection(c.id)
                      }}
                    >
                      <span className={styles.rowTitle}>{c.name}</span>
                      <span className={`mono ${styles.rowCode}`}>{c.id}</span>
                    </button>
                  </th>
                  <td data-label={m.shifts}>{shiftsText(c, locale) || '—'}</td>
                  <td data-label={m.hoursPerWeek} className={styles.num}>
                    {hours().format(weeklyHours(c))} h
                  </td>
                  <td data-label={m.closures} className={styles.num}>
                    {c.holidays.length}
                  </td>
                  <td data-label={m.resources} className={styles.num}>
                    {resources.data ? usage(c.id) : '…'}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </Card>

      {formOpen && (
        <aside className={shared.panel} aria-label={m.calendarDetail}>
          <Card>
            <CalendarForm
              key={selection ?? 'none'}
              calendar={selected}
              usedBy={selected ? usage(selected.id) : 0}
              onSaved={(saved) => setSelection(saved.id)}
              onCancel={() => setSelectionState(null)}
            />
          </Card>
        </aside>
      )}
    </div>
  )
}
