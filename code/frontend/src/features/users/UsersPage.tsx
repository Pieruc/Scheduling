import { Button } from 'primereact/button'
import { confirmDialog } from 'primereact/confirmdialog'
import { Dropdown } from 'primereact/dropdown'
import { IconField } from 'primereact/iconfield'
import { InputIcon } from 'primereact/inputicon'
import { InputText } from 'primereact/inputtext'
import { SelectButton } from 'primereact/selectbutton'
import { Skeleton } from 'primereact/skeleton'
import { useState } from 'react'
import { ApiError, errorMessage } from '@/api/errors'
import type { ManagedUser, Role } from '@/api/types/auth'
import { useToast } from '@/app/toast/toastContext'
import { Card } from '@/components/Card'
import { ErrorState } from '@/components/ErrorState'
import { PageHeader } from '@/components/PageHeader'
import { StatusTag } from '@/components/StatusTag'
import { useUser } from '@/features/auth/authContext'
import { ROLE_LABEL } from '@/features/auth/permissions'
import { formatDateTime, formatShortDate } from '@/lib/format'
import type { Tone } from '@/lib/labels'
import { common } from '@/i18n/common'
import { msg, useMessages } from '@/i18n/core'
import { useApproveUser, useRejectRegistration, useUpdateUser, useUsers } from './hooks'
import { usersMessages } from './messages'
import styles from './users.module.css'

/** Ruoli nella lingua scelta: si costruiscono a ogni render */
const roleOptions = () =>
  (Object.keys(ROLE_LABEL) as Role[]).map((r) => ({ value: r, label: ROLE_LABEL[r] }))

const STATUS = {
  PENDING: { label: 'pending', tone: 'amber' },
  ACTIVE: { label: 'active', tone: 'green' },
  DISABLED: { label: 'disabled', tone: 'grey' },
} as const satisfies Record<ManagedUser['status'], { label: string; tone: Tone }>

/** Messaggi nella lingua scelta per i codici di conflitto del backend (contratto A.1) */
function failure(error: unknown) {
  const code = error instanceof ApiError ? error.errors[0]?.code : undefined
  const m = msg(usersMessages)
  switch (code) {
    case 'SELF_LOCKOUT':
      return m.selfLockout
    case 'NOT_PENDING':
      return m.notPending
    case 'USER_PENDING':
      return m.userPending
    default:
      return errorMessage(error)
  }
}

/** Una registrazione in attesa: si sceglie il ruolo e si approva, oppure si rifiuta */
function PendingRow({ user }: { user: ManagedUser }) {
  const toast = useToast()
  const approve = useApproveUser()
  const reject = useRejectRegistration()
  const [role, setRole] = useState<Role | null>(null)
  const busy = approve.isPending || reject.isPending
  const m = useMessages(usersMessages)
  const c = useMessages(common)

  const askReject = () =>
    confirmDialog({
      header: m.rejectTitle(user.fullName),
      message: m.rejectText,
      icon: 'pi pi-exclamation-triangle',
      acceptLabel: m.reject,
      rejectLabel: c.cancel,
      acceptClassName: 'p-button-danger',
      defaultFocus: 'reject',
      accept: () =>
        reject.mutate(user.id, {
          onSuccess: () => toast.success(msg(usersMessages).requestRejected, user.username),
          onError: (e) => toast.error(msg(usersMessages).rejectFailed, failure(e)),
        }),
    })

  return (
    <li className={styles.pending}>
      <div className={styles.who}>
        <span className={styles.name}>{user.fullName}</span>
        <span className={styles.meta}>
          <span className="mono">{user.username}</span> · {user.email} · {m.requested}{' '}
          {formatDateTime(user.createdAt)}
        </span>
      </div>
      <div className={styles.pendingActions}>
        <label htmlFor={`role-${user.id}`} className="visually-hidden">
          {m.roleFor(user.fullName)}
        </label>
        <Dropdown
          inputId={`role-${user.id}`}
          value={role}
          options={roleOptions()}
          onChange={(e) => setRole(e.value)}
          placeholder={m.chooseRole}
          className={styles.roleSelect}
        />
        <Button
          label={m.approve}
          icon="pi pi-check"
          disabled={!role || busy}
          loading={approve.isPending}
          onClick={() =>
            approve.mutate(
              { id: user.id, role: role! },
              {
                onSuccess: () =>
                  toast.success(
                    msg(usersMessages).approved,
                    `${user.fullName} · ${ROLE_LABEL[role!]}`,
                  ),
                onError: (e) => toast.error(msg(usersMessages).approveFailed, failure(e)),
              },
            )
          }
          aria-label={m.approveLabel(user.fullName)}
        />
        <Button
          label={m.reject}
          severity="danger"
          text
          disabled={busy}
          onClick={askReject}
          aria-label={m.rejectLabel(user.fullName)}
        />
      </div>
    </li>
  )
}

/** /utenti (solo ADMIN): richieste di registrazione e gestione degli account */
export function UsersPage() {
  const me = useUser()
  const toast = useToast()
  const { data, isPending, isError, error, refetch } = useUsers()
  const update = useUpdateUser()
  const [filter, setFilter] = useState('all')
  const [search, setSearch] = useState('')
  const m = useMessages(usersMessages)
  const c = useMessages(common)
  const filters = [
    { value: 'all', label: m.all },
    { value: 'ACTIVE', label: m.actives },
    { value: 'DISABLED', label: m.disableds },
  ]

  const pending = data?.filter((u) => u.status === 'PENDING') ?? []
  const q = search.trim().toLowerCase()
  const others = (data ?? [])
    .filter((u) => u.status !== 'PENDING')
    .filter((u) => filter === 'all' || u.status === filter)
    .filter(
      (u) =>
        !q ||
        u.fullName.toLowerCase().includes(q) ||
        u.username.toLowerCase().includes(q) ||
        u.email.toLowerCase().includes(q),
    )

  const change = (u: ManagedUser, body: { role?: Role; active?: boolean }, done: string) =>
    update.mutate(
      { id: u.id, body },
      {
        onSuccess: () => toast.success(done, u.fullName),
        onError: (e) => toast.error(msg(usersMessages).changeFailed, failure(e)),
      },
    )

  const toggleActive = (u: ManagedUser) => {
    if (u.status === 'DISABLED') return change(u, { active: true }, m.reactivated)
    confirmDialog({
      header: m.disableTitle(u.fullName),
      message: m.disableText,
      icon: 'pi pi-exclamation-triangle',
      acceptLabel: m.disable,
      rejectLabel: c.cancel,
      acceptClassName: 'p-button-danger',
      defaultFocus: 'reject',
      accept: () => change(u, { active: false }, m.deactivated),
    })
  }

  return (
    <>
      <PageHeader title={m.title} subtitle={m.subtitle} />

      <Card title={m.pendingRequests(data ? pending.length : null)}>
        {isPending && <Skeleton height="80px" />}
        {isError && <ErrorState error={error} onRetry={() => refetch()} />}
        {data &&
          (pending.length === 0 ? (
            <p className={styles.muted}>{m.noPending}</p>
          ) : (
            <ul className={styles.pendingList}>
              {pending.map((u) => (
                <PendingRow key={u.id} user={u} />
              ))}
            </ul>
          ))}
      </Card>

      <Card title={m.accounts}>
        <div className={styles.toolbar}>
          <IconField iconPosition="left" className={styles.search}>
            <InputIcon className="pi pi-search" />
            <InputText
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder={m.searchPlaceholder}
              aria-label={m.searchLabel}
            />
          </IconField>
          <SelectButton
            value={filter}
            options={filters}
            onChange={(e) => e.value && setFilter(e.value)}
            allowEmpty={false}
            aria-label={m.whichAccounts}
          />
        </div>
        {isPending && <Skeleton height="200px" />}
        {data && (
          <table className={styles.table}>
            <caption className="visually-hidden">{m.caption}</caption>
            <thead>
              <tr>
                <th scope="col">{m.user}</th>
                <th scope="col">{m.email}</th>
                <th scope="col">{m.role}</th>
                <th scope="col">{m.status}</th>
                <th scope="col">{m.approvedCol}</th>
                <th scope="col">
                  <span className="visually-hidden">{m.actions}</span>
                </th>
              </tr>
            </thead>
            <tbody>
              {others.length === 0 && (
                <tr>
                  <td colSpan={6} className={styles.muted}>
                    {m.noMatch}
                  </td>
                </tr>
              )}
              {others.map((u) => {
                const self = u.id === me.id || u.username === me.username
                const status = STATUS[u.status]
                return (
                  <tr key={u.id} className={u.status === 'DISABLED' ? styles.disabled : undefined}>
                    <th scope="row">
                      <span className={styles.name}>{u.fullName}</span>
                      {self && <span className={styles.you}>{m.you}</span>}
                      <br />
                      <span className={`mono ${styles.meta}`}>{u.username}</span>
                    </th>
                    <td>{u.email}</td>
                    <td>
                      <label htmlFor={`urole-${u.id}`} className="visually-hidden">
                        {m.roleOf(u.fullName)}
                      </label>
                      <Dropdown
                        inputId={`urole-${u.id}`}
                        value={u.role}
                        options={roleOptions()}
                        onChange={(e) =>
                          e.value !== u.role &&
                          change(u, { role: e.value }, m.roleChanged(ROLE_LABEL[e.value as Role]))
                        }
                        // Il proprio ruolo di amministratore non si toglie (SELF_LOCKOUT)
                        disabled={self || update.isPending}
                        className={styles.roleSelect}
                      />
                    </td>
                    <td>
                      <StatusTag label={m[status.label]} tone={status.tone} />
                    </td>
                    <td>{u.approvedAt ? formatShortDate(u.approvedAt) : '—'}</td>
                    <td className={styles.actions}>
                      {self ? (
                        <span className={styles.meta}>{m.itsYou}</span>
                      ) : (
                        <Button
                          label={u.status === 'DISABLED' ? m.reactivate : m.disable}
                          severity={u.status === 'DISABLED' ? undefined : 'danger'}
                          text
                          disabled={update.isPending}
                          onClick={() => toggleActive(u)}
                          aria-label={`${u.status === 'DISABLED' ? m.reactivate : m.disable} ${u.fullName}`}
                        />
                      )}
                    </td>
                  </tr>
                )
              })}
            </tbody>
          </table>
        )}
      </Card>
    </>
  )
}
