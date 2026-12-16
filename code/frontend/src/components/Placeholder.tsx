import { useLang } from '@/i18n/core'
import styles from './Placeholder.module.css'

/** Riquadro temporaneo per le pagine non ancora sviluppate. Da rimuovere man mano. */
export function Placeholder({ screen }: { screen: string }) {
  const italian = useLang() === 'it'
  return (
    <div className={styles.box}>
      <i className="pi pi-wrench" aria-hidden="true" />
      <span>
        {italian
          ? 'Pagina in costruzione · riferimento: mockup v2, schermata '
          : 'Page under construction · reference: mockup v2, screen '}
        <b>{screen}</b>
      </span>
    </div>
  )
}
