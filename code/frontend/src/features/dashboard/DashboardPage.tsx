import { Button } from 'primereact/button'
import { useNavigate } from 'react-router'
import { PageHeader } from '@/components/PageHeader'
import { useCan } from '@/features/auth/authContext'
import { AlertsCard } from './components/AlertsCard'
import { KpiRow } from './components/KpiRow'
import { RecentRequestsCard } from './components/RecentRequestsCard'
import { UtilizationCard } from './components/UtilizationCard'
import { useMessages } from '@/i18n/core'
import styles from './components/dashboard.module.css'
import { dashboardMessages } from './messages'

/** Mockup v2, schermata 1. Ogni sezione carica i suoi dati: un errore non blocca le altre. */
export function DashboardPage() {
  // Solo il pianificatore crea nuove richieste
  const canPlan = useCan('plan')
  const navigate = useNavigate()
  const m = useMessages(dashboardMessages)

  return (
    <>
      <PageHeader
        title="Dashboard"
        subtitle={m.subtitle}
        actions={
          canPlan && (
            <Button label={m.newPlan} icon="pi pi-plus" onClick={() => navigate('/pianifica')} />
          )
        }
      />
      <KpiRow />
      <div className={styles.columns}>
        <AlertsCard />
        <UtilizationCard />
      </div>
      <RecentRequestsCard />
    </>
  )
}
