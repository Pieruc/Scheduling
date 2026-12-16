import { IconField } from 'primereact/iconfield'
import { InputIcon } from 'primereact/inputicon'
import { InputText } from 'primereact/inputtext'
import { SelectButton } from 'primereact/selectbutton'
import { Skeleton } from 'primereact/skeleton'
import { useMemo, useState } from 'react'
import { NavLink } from 'react-router'
import { Card } from '@/components/Card'
import { ErrorState } from '@/components/ErrorState'
import { StatusTag } from '@/components/StatusTag'
import { formatShortDate } from '@/lib/format'
import { priorityLabel } from '@/lib/labels'
import { useOrders } from '../hooks'
import { useMessages } from '@/i18n/core'
import { ordersMessages } from '../messages'
import styles from './orders.module.css'

/** Stati che contano come "da pianificare o in corso" */
const OPEN_STATES = ['OPEN', 'PLANNED', 'IN_PROGRESS']

export function OrderList() {
  const { data, isPending, isError, error, refetch } = useOrders()
  const [filter, setFilter] = useState('open')
  const m = useMessages(ordersMessages)
  const filters = [
    { label: m.filterOpen, value: 'open' },
    { label: m.filterAll, value: 'all' },
  ]
  const [search, setSearch] = useState('')

  const rows = useMemo(() => {
    const q = search.trim().toLowerCase()
    return (data ?? [])
      .filter((o) => filter === 'all' || OPEN_STATES.includes(o.status))
      .filter(
        (o) =>
          !q ||
          o.id.toLowerCase().includes(q) ||
          o.customer.toLowerCase().includes(q) ||
          o.description.toLowerCase().includes(q),
      )
  }, [data, filter, search])

  return (
    <Card className={styles.listCard}>
      <div className={styles.listTools}>
        <IconField iconPosition="left" className={styles.search}>
          <InputIcon className="pi pi-search" />
          <InputText
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder={m.search}
            aria-label={m.search}
          />
        </IconField>
        <SelectButton
          value={filter}
          options={filters}
          onChange={(e) => e.value && setFilter(e.value)}
          allowEmpty={false}
          aria-label={m.whichOrders}
        />
      </div>

      {isPending && [0, 1, 2, 3].map((i) => <Skeleton key={i} height="64px" />)}
      {isError && <ErrorState error={error} onRetry={() => refetch()} />}
      {data && rows.length === 0 && <p className={styles.muted}>{m.noMatch}</p>}

      <nav aria-label={m.ordersNav}>
        <ul className={styles.list}>
          {rows.map((o) => {
            const priority = priorityLabel(o.priority)
            return (
              <li key={o.id}>
                <NavLink
                  to={`/commesse/${o.id}`}
                  className={({ isActive }) =>
                    isActive ? `${styles.orderLink} ${styles.orderActive}` : styles.orderLink
                  }
                >
                  <span className={styles.orderMain}>
                    <span className="mono">{o.id}</span>
                    <span className={styles.customer}>{o.customer}</span>
                  </span>
                  <span className={styles.orderMeta}>
                    {o.dueDate ? (
                      <span>{formatShortDate(o.dueDate)}</span>
                    ) : (
                      <span className={styles.missing}>{m.dueMissing}</span>
                    )}
                    <StatusTag label={priority.label} tone={priority.tone} />
                  </span>
                </NavLink>
              </li>
            )
          })}
        </ul>
      </nav>
    </Card>
  )
}
