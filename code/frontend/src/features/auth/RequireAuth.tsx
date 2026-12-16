import type { ReactNode } from 'react'
import { Link, Navigate, useLocation } from 'react-router'
import { PageHeader } from '@/components/PageHeader'
import { defineMessages, useMessages } from '@/i18n/core'
import { useAuth } from './authContext'
import { can, homeOf, type Permission } from './permissions'
import styles from './auth.module.css'

const messages = defineMessages(
  {
    title: 'Access not allowed',
    text: 'This page is not available with your role.',
    home: 'Back to the home page',
  },
  {
    title: 'Accesso non consentito',
    text: 'Questa pagina non è disponibile con il tuo ruolo.',
    home: 'Torna alla pagina iniziale',
  },
)

type RequireAuthProps = {
  /** Permesso necessario; assente = basta essere collegati */
  permission?: Permission
  children: ReactNode
}

/**
 * Protegge una rotta: senza sessione porta al login (e poi si torna qui);
 * con un ruolo non ammesso mostra un messaggio con il link alla propria pagina.
 */
export function RequireAuth({ permission, children }: RequireAuthProps) {
  const { user } = useAuth()
  const location = useLocation()
  const m = useMessages(messages)

  if (!user) return <Navigate to="/login" replace state={{ from: location }} />
  if (permission && !can(user, permission)) {
    // L'operatore che apre una pagina d'ufficio va dritto alle sue attività, e viceversa
    if (permission === 'office' || permission === 'operator') {
      return <Navigate to={homeOf(user)} replace />
    }
    return (
      <>
        <PageHeader title={m.title} />
        <p className={styles.denied}>
          {m.text} <Link to={homeOf(user)}>{m.home}</Link>.
        </p>
      </>
    )
  }
  return children
}
