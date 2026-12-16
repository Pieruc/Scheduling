import { NavLink } from 'react-router'
import { Logo } from '@/components/Logo'
import { useAuth } from '@/features/auth/authContext'
import { can, type Permission } from '@/features/auth/permissions'
import { UserBox } from '@/features/auth/UserBox'
import { useActiveModels } from '@/features/model-info/hooks'
import { useUsers } from '@/features/users/hooks'
import { defineMessages, useMessages } from '@/i18n/core'
import { LanguageSwitch } from '@/i18n/LanguageSwitch'
import styles from './Sidebar.module.css'

/** "m2-policy-1.3.0" -> "M2 Policy v1.3" */
function shortModelName(version: string) {
  const m = version.match(/^m(\d+)-(\w+)-(\d+\.\d+)/)
  if (!m) return version
  return `M${m[1]} ${m[2][0].toUpperCase()}${m[2].slice(1)} v${m[3]}`
}

const messages = defineMessages(
  {
    dashboard: 'Dashboard',
    orders: 'Orders',
    newPlan: 'New plan',
    plans: 'Plans',
    system: 'System',
    configuration: 'Configuration',
    model: 'AI model',
    users: 'Users',
    audit: 'Audit',
    noModel: 'none (fallback rules)',
    unavailable: 'not available',
    pending: (n: number) => `${n} ${n === 1 ? 'request' : 'requests'} pending`,
    nav: 'Main navigation',
    activeModel: 'Active model',
    language: 'Language',
  },
  {
    dashboard: 'Dashboard',
    orders: 'Commesse',
    newPlan: 'Nuova pianificazione',
    plans: 'Piani',
    system: 'Sistema',
    configuration: 'Configurazione',
    model: 'Modello AI',
    users: 'Utenti',
    audit: 'Audit',
    noModel: 'nessuno (regole di riserva)',
    unavailable: 'non disponibile',
    pending: (n: number) => `${n} ${n === 1 ? 'richiesta' : 'richieste'} in attesa`,
    nav: 'Navigazione principale',
    activeModel: 'Modello attivo',
    language: 'Lingua',
  },
)
type NavLabel =
  | 'dashboard'
  | 'orders'
  | 'newPlan'
  | 'plans'
  | 'system'
  | 'configuration'
  | 'model'
  | 'users'
  | 'audit'

/** permission: chi vede la voce (assente = tutti quelli che usano questo layout) */
type NavItem = { to: string; label: NavLabel; end?: boolean; permission?: Permission }
type NavGroup = { title?: NavLabel; items: NavItem[] }

/** Voci del menu, filtrate per ruolo */
const NAV: NavGroup[] = [
  {
    items: [
      { to: '/', label: 'dashboard', end: true },
      { to: '/commesse', label: 'orders' },
      { to: '/pianifica', label: 'newPlan', permission: 'plan' },
      { to: '/piani', label: 'plans' },
    ],
  },
  {
    title: 'system',
    items: [
      { to: '/configurazione', label: 'configuration' },
      { to: '/modello', label: 'model' },
      { to: '/utenti', label: 'users', permission: 'admin' },
      { to: '/audit', label: 'audit', permission: 'admin' },
    ],
  },
]

type SidebarProps = {
  id: string
  /** Sotto i 960px la sidebar è un menu a tutto schermo: open dice se è aperto */
  open: boolean
}

export function Sidebar({ id, open }: SidebarProps) {
  const { data: models, isError: modelsError } = useActiveModels()
  const { user } = useAuth()
  const m = useMessages(messages)
  // L'amministratore vede quante registrazioni aspettano la sua approvazione
  const { data: users } = useUsers(can(user, 'admin'))
  const pending = users?.filter((u) => u.status === 'PENDING').length ?? 0
  const modelLabel = models
    ? models.policy
      ? shortModelName(models.policy.version)
      : m.noModel
    : modelsError
      ? m.unavailable
      : '…'

  return (
    <nav id={id} className={styles.sidebar} data-open={open} aria-label={m.nav}>
      <div className={styles.logo}>
        <Logo />
      </div>

      {NAV.map((group, i) => (
        <div key={group.title ?? i} className={styles.group}>
          {group.title && <div className={styles.groupTitle}>{m[group.title]}</div>}
          {group.items
            .filter((item) => !item.permission || can(user, item.permission))
            .map((item) => (
              <NavLink
                key={item.to}
                to={item.to}
                end={item.end}
                className={({ isActive }) =>
                  isActive ? `${styles.link} ${styles.active}` : styles.link
                }
              >
                {m[item.label]}
                {item.to === '/utenti' && pending > 0 && (
                  <span className={styles.badge} aria-label={m.pending(pending)}>
                    {pending}
                  </span>
                )}
              </NavLink>
            ))}
        </div>
      ))}

      <div className={styles.footer}>
        <div className={styles.language}>
          {m.language}
          <LanguageSwitch />
        </div>
        <UserBox />
        <span>
          {m.activeModel} <span>{modelLabel}</span>
        </span>
      </div>
    </nav>
  )
}
