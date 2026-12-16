import { Outlet } from 'react-router'
import { Logo } from '@/components/Logo'
import { UserBox } from '@/features/auth/UserBox'
import { common } from '@/i18n/common'
import { useMessages } from '@/i18n/core'
import { LanguageSwitch } from '@/i18n/LanguageSwitch'
import styles from './OperatorLayout.module.css'

/** Layout dell'operatore: barra in alto, niente sidebar, contenuto centrato. */
export function OperatorLayout() {
  const c = useMessages(common)
  return (
    <div className={styles.shell}>
      <a href="#contenuto" className="skip-link">
        {c.skipToContent}
      </a>
      <header className={styles.topbar}>
        <Logo />
        <div className={styles.right}>
          <LanguageSwitch />
          <UserBox className={styles.user} />
        </div>
      </header>
      <main id="contenuto" tabIndex={-1} className={styles.content}>
        <Outlet />
      </main>
    </div>
  )
}
