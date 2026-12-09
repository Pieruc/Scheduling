import type { ModelsStatus } from '@/api/types/models'
import { Card } from '@/components/Card'
import { formatPercent } from '@/lib/format'
import styles from './modelInfo.module.css'

const SOURCES = [
  { name: 'AI · Policy', detail: 'di norma' },
  { name: 'Regole ATC / EDD', detail: 'se costano meno, o se la policy non risponde' },
]

/**
 * Da dove vengono i piani (decisioni P5 e P6 della parte AI): per ogni richiesta il servizio
 * costruisce i piani della policy e delle regole e tiene il più economico. Niente CP-SAT in
 * esercizio e niente soglia di confidenza.
 */
export function FallbackCard({ status }: { status: ModelsStatus }) {
  const p = status.plansBySolver
  const total = p.POLICY + p.ATC + p.EDD
  const share = (n: number) => (total > 0 ? ` · ${formatPercent(n / total)}` : '')
  const tiles = [
    { label: 'Piani dall’AI', value: p.POLICY },
    { label: 'Piani dalle regole ATC / EDD', value: p.ATC + p.EDD },
  ]

  return (
    <Card title="Da dove vengono i piani">
      <p className={styles.text}>
        Per ogni richiesta il servizio AI costruisce i piani con la policy e con le regole classiche
        ATC ed EDD, e tiene il più conveniente secondo i pesi scelti: il piano proposto non è mai
        peggiore di quello delle regole. Se il servizio AI non risponde, la richiesta non parte e si
        riprova più tardi.
      </p>
      <ol className={styles.chain}>
        {SOURCES.map((step, i) => (
          <li key={step.name} className={i === 0 ? styles.chainFirst : undefined}>
            <span className={styles.chainName}>{step.name}</span>
            <span className={styles.chainDetail}>{step.detail}</span>
          </li>
        ))}
      </ol>
      <div className={styles.tiles}>
        {tiles.map((t) => (
          <div key={t.label} className={styles.tile}>
            <span className={styles.tileLabel}>{t.label}</span>
            <span className={styles.tileValue}>{t.value}</span>
            <span className={styles.tileNote}>
              {t.value === 1 ? 'piano' : 'piani'}
              {share(t.value)}
            </span>
          </div>
        ))}
      </div>
      <p className={styles.note}>
        Ultimi {status.days} giorni · {total} piani in tutto.
      </p>
    </Card>
  )
}
