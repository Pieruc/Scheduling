import type { ModelsStatus } from '@/api/types/models'
import { Card } from '@/components/Card'
import { formatPercent } from '@/lib/format'
import { useMessages } from '@/i18n/core'
import { modelMessages } from '../messages'
import styles from './modelInfo.module.css'

/**
 * Da dove vengono i piani (decisioni P5 e P6 della parte AI): per ogni richiesta il servizio
 * costruisce i piani della policy e delle regole e tiene il più economico. Niente CP-SAT in
 * esercizio e niente soglia di confidenza.
 */
export function FallbackCard({ status }: { status: ModelsStatus }) {
  const m = useMessages(modelMessages)
  const sources = [
    { name: m.sourceAi, detail: m.sourceAiDetail },
    { name: m.sourceRules, detail: m.sourceRulesDetail },
  ]
  const p = status.plansBySolver
  const total = p.POLICY + p.ATC + p.EDD
  const share = (n: number) => (total > 0 ? ` · ${formatPercent(n / total)}` : '')
  const tiles = [
    { label: m.plansFromAi, value: p.POLICY },
    { label: m.plansFromRules, value: p.ATC + p.EDD },
  ]

  return (
    <Card title={m.whereFrom}>
      <p className={styles.text}>{m.whereFromText}</p>
      <ol className={styles.chain}>
        {sources.map((step, i) => (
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
              {m.plans(t.value)}
              {share(t.value)}
            </span>
          </div>
        ))}
      </div>
      <p className={styles.note}>{m.lastDays(status.days, total)}</p>
    </Card>
  )
}
