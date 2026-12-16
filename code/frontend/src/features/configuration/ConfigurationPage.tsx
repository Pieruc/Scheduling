import { useCan } from '@/features/auth/authContext'
import { NavLink, useParams } from 'react-router'
import { PageHeader } from '@/components/PageHeader'
import { useMessages } from '@/i18n/core'
import styles from './ConfigurationPage.module.css'
import { configMessages } from './messages'
import { CalendarsTab } from './calendars/CalendarsTab'
import { ProfilesTab } from './profiles/ProfilesTab'
import { ResourcesTab } from './resources/ResourcesTab'
import { SkillsTab } from './skills/SkillsTab'

/** Le tab della configurazione: ognuna ha il suo URL (/configurazione/risorse, ...). */
const CONFIG_TABS = [
  { slug: 'risorse', label: 'tabResources' },
  { slug: 'calendari', label: 'tabCalendars' },
  { slug: 'competenze', label: 'tabSkills' },
  { slug: 'profili', label: 'tabProfiles' },
] as const

export function ConfigurationPage() {
  const canWrite = useCan('configWrite')
  const { tab } = useParams()
  const m = useMessages(configMessages)
  const current = CONFIG_TABS.find((t) => t.slug === tab) ?? CONFIG_TABS[0]

  return (
    <>
      <PageHeader title={m.title} subtitle={m.subtitle} />
      {!canWrite && (
        <p className={styles.readOnly} role="note">
          <i className="pi pi-lock" aria-hidden="true" /> {m.readOnly}
        </p>
      )}
      <nav className={styles.tabs} aria-label={m.sections}>
        {CONFIG_TABS.map((t) => (
          <NavLink
            key={t.slug}
            to={`/configurazione/${t.slug}`}
            className={() => (t.slug === current.slug ? styles.active : undefined)}
          >
            {m[t.label]}
          </NavLink>
        ))}
      </nav>
      {current.slug === 'risorse' && <ResourcesTab />}
      {current.slug === 'calendari' && <CalendarsTab />}
      {current.slug === 'competenze' && <SkillsTab />}
      {current.slug === 'profili' && <ProfilesTab />}
    </>
  )
}
