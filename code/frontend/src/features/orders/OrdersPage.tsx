import { Button } from 'primereact/button'
import { useState } from 'react'
import { Navigate, useNavigate, useParams } from 'react-router'
import { Card } from '@/components/Card'
import { PageHeader } from '@/components/PageHeader'
import { useMessages } from '@/i18n/core'
import { OrderDetail } from './components/OrderDetail'
import { OrderForm } from './components/OrderForm'
import { OrderList } from './components/OrderList'
import { useOrders } from './hooks'
import { ordersMessages } from './messages'
import styles from './components/orders.module.css'

/** Mockup v2, schermata 2: elenco a sinistra, commessa scelta a destra (/commesse/:orderId). */
export function OrdersPage() {
  const { orderId } = useParams()
  const navigate = useNavigate()
  const [creating, setCreating] = useState(false)
  const m = useMessages(ordersMessages)
  const { data: orders } = useOrders()
  const selected = orders?.find((o) => o.id === orderId)
  // Commesse pronte per un piano: aperte e con almeno un'attività
  const ready = orders?.filter((o) => o.status === 'OPEN' && o.activityCount > 0) ?? []

  // Senza commessa scelta si apre la prima aperta: il dettaglio non resta mai vuoto.
  if (orders && !orderId) {
    const first = orders.find((o) => o.status === 'OPEN') ?? orders[0]
    if (first) return <Navigate to={`/commesse/${first.id}`} replace />
  }

  return (
    <>
      <PageHeader
        title={m.title}
        subtitle={m.subtitle}
        actions={
          <>
            {ready.length > 0 && (
              <Button
                label={m.planOpen(ready.length)}
                icon="pi pi-calendar-plus"
                outlined
                onClick={() => navigate(`/pianifica?commesse=${ready.map((o) => o.id).join(',')}`)}
              />
            )}
            <Button label={m.newOrder} icon="pi pi-plus" onClick={() => setCreating(true)} />
          </>
        }
      />
      {creating && (
        <OrderForm
          onClose={(saved) => {
            setCreating(false)
            if (saved) navigate(`/commesse/${saved.id}`)
          }}
        />
      )}
      <div className={styles.layout}>
        <OrderList />
        {selected && <OrderDetail order={selected} />}
        {orders && orderId && !selected && (
          <Card>
            <p className={styles.muted}>{m.notFound(orderId)}</p>
          </Card>
        )}
      </div>
    </>
  )
}
