import type { AuditAction, AuditRecord } from '@/api/types/audit'
import { msg, perLang } from '@/i18n/core'
import type { Tone } from '@/lib/labels'
import { auditMessages } from './messages'

const pct = perLang((locale) => new Intl.NumberFormat(locale, { maximumFractionDigits: 2 }))

/** Azione in parole; per le decisioni dice quale */
export function actionInfo(r: AuditRecord): { label: string; tone: Tone } {
  const m = msg(auditMessages)
  switch (r.action) {
    case 'PLAN_GENERATED':
      return { label: m.plansGenerated, tone: 'blue' }
    case 'RESCHEDULE':
      return { label: m.reschedule, tone: 'amber' }
    case 'FALLBACK_USED':
      return r.solver
        ? { label: m.fallbackUsed, tone: 'grey' }
        : { label: m.aiUnavailable, tone: 'red' }
    case 'DECISION':
      if (r.details?.decision === 'APPROVE') return { label: m.approved, tone: 'green' }
      if (r.details?.decision === 'REJECT') return { label: m.rejected, tone: 'red' }
      return { label: m.modified, tone: 'amber' }
  }
}

const ACTION_KEY = {
  all: 'allActions',
  PLAN_GENERATED: 'plansGenerated',
  DECISION: 'decisions',
  RESCHEDULE: 'reschedules',
  FALLBACK_USED: 'fallbackUsed',
} as const satisfies Record<AuditAction | 'all', string>

/** Le etichette si leggono al momento dell'uso, nella lingua scelta */
export const ACTION_OPTIONS: { value: AuditAction | 'all'; readonly label: string }[] = (
  Object.keys(ACTION_KEY) as (AuditAction | 'all')[]
).map((value) => ({
  value,
  get label() {
    return msg(auditMessages)[ACTION_KEY[value]]
  },
}))

export const userLabel = (user: string) => (user === 'system' ? msg(auditMessages).system : user)

/** "m2-policy-1.3.0" -> "m2-1.3.0" */
const shortVersion = (v: string) => v.replace(/-(policy|context)-/, '-')

/** Il backend manda il tipo di evento (RESOURCE_DOWN), il mock una frase già pronta */
const TRIGGER: Record<string, 'machineDown' | 'urgentOrder' | 'delay'> = {
  RESOURCE_DOWN: 'machineDown',
  URGENT_ORDER: 'urgentOrder',
  DELAY: 'delay',
}

/** Chi ha calcolato il piano: "POLICY · m2-1.3.0", "ATC (confidenza 0,48)", "evento: guasto S2" */
export function engineText(r: AuditRecord): string {
  const m = msg(auditMessages)
  if (r.action === 'RESCHEDULE') {
    const t = r.details?.trigger
    return t ? m.event(TRIGGER[t] ? m[TRIGGER[t]] : t) : '—'
  }
  if (r.action === 'FALLBACK_USED' && r.solver) {
    const c = r.details?.confidence
    return c !== undefined ? m.confidence(r.solver, pct().format(c)) : r.solver
  }
  if (!r.solver) return '—'
  if (r.solver === 'MANUAL') return m.manual
  return r.modelVersion && r.solver === 'POLICY'
    ? `${r.solver} · ${shortVersion(r.modelVersion)}`
    : r.solver
}

/** Piani coinvolti: "PLAN-0041/42/43" se la richiesta ne ha generati tre */
export function plansText(r: AuditRecord): string {
  const ids = r.details?.planIds
  if (!ids || ids.length < 2) return r.planId
  return [ids[0], ...ids.slice(1).map((id) => id.slice(-2))].join('/')
}

/** "sha256:9f2c…c07e1" -> "9f2c…e1" */
export function shortHash(hash: string | null): string {
  if (!hash) return '—'
  const hex = hash.replace(/^sha256:/, '')
  return `${hex.slice(0, 4)}…${hex.slice(-2)}`
}

/** CSV per Excel: separatore ";" e BOM, così gli accenti si leggono bene. Intestazioni nella lingua scelta. */
export function toCsv(records: AuditRecord[]): string {
  const head = msg(auditMessages).csvHead.split(';')
  const cell = (v: string | null | undefined) => `"${(v ?? '').replace(/"/g, '""')}"`
  const rows = records.map((r) =>
    [
      r.id,
      r.timestamp,
      actionInfo(r).label,
      plansText(r),
      r.details?.newPlanId,
      userLabel(r.user),
      engineText(r),
      r.modelVersion,
      r.inputHash,
      r.outputHash,
      r.details?.reason,
      r.details?.changes?.join(' | '),
    ]
      .map(cell)
      .join(';'),
  )
  return '﻿' + [head.map(cell).join(';'), ...rows].join('\r\n')
}
