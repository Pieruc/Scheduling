import { Button } from 'primereact/button'
import { errorMessage } from '@/api/errors'
import { common } from '@/i18n/common'
import { useMessages } from '@/i18n/core'
import styles from './ErrorState.module.css'

type ErrorStateProps = {
  error: unknown
  /** Se presente, mostra il pulsante "Riprova" */
  onRetry?: () => void
}

/** Messaggio d'errore di una sezione, con il motivo nella lingua scelta e "Riprova". */
export function ErrorState({ error, onRetry }: ErrorStateProps) {
  const c = useMessages(common)
  return (
    <div className={styles.error} role="alert">
      <i className="pi pi-exclamation-circle" aria-hidden="true" />
      <span className={styles.text}>{errorMessage(error)}</span>
      {onRetry && (
        <Button label={c.retry} icon="pi pi-refresh" size="small" outlined onClick={onRetry} />
      )}
    </div>
  )
}
