import { defineMessages, setLang, useLang, useMessages } from './core'
import styles from './LanguageSwitch.module.css'

const messages = defineMessages(
  {
    label: 'Interface language',
    english: 'English',
    italian: 'Italian',
    switchTo: 'Switch to Italian',
  },
  {
    label: 'Lingua dell’interfaccia',
    english: 'Inglese',
    italian: 'Italiano',
    switchTo: 'Passa all’inglese',
  },
)

/**
 * Interruttore EN / IT: il cursore scorre sulla lingua attiva, un clic (o Spazio / Invio)
 * passa all'altra. Pensato per sfondi scuri: barra laterale, barra dell'operatore, login.
 */
export function LanguageSwitch({ className }: { className?: string }) {
  const lang = useLang()
  const m = useMessages(messages)
  const italian = lang === 'it'

  return (
    <button
      type="button"
      role="switch"
      aria-checked={italian}
      aria-label={`${m.label}: ${italian ? m.italian : m.english}`}
      title={m.switchTo}
      className={`${styles.switch} ${className ?? ''}`}
      onClick={() => setLang(italian ? 'en' : 'it')}
    >
      <span className={styles.track} data-lang={lang} aria-hidden="true">
        <span className={styles.thumb} />
        <span className={styles.option} data-active={!italian}>
          EN
        </span>
        <span className={styles.option} data-active={italian}>
          IT
        </span>
      </span>
    </button>
  )
}
