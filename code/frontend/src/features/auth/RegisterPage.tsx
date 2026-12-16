import { zodResolver } from '@hookform/resolvers/zod'
import { useMutation } from '@tanstack/react-query'
import { Button } from 'primereact/button'
import { InputText } from 'primereact/inputtext'
import { Password } from 'primereact/password'
import { useEffect, useState } from 'react'
import { Controller, useForm, type FieldPath } from 'react-hook-form'
import { Link, Navigate } from 'react-router'
import { z } from 'zod'
import { register } from '@/api/auth'
import { ApiError, errorMessage } from '@/api/errors'
import { FormField } from '@/components/FormField'
import { Logo } from '@/components/Logo'
import { defineMessages, msg, useMessages } from '@/i18n/core'
import { LanguageSwitch } from '@/i18n/LanguageSwitch'
import { useAuth } from './authContext'
import { homeOf } from './permissions'
import styles from './auth.module.css'

const messages = defineMessages(
  {
    fullNameRequired: 'Enter your full name.',
    max120: 'At most 120 characters.',
    min3: 'At least 3 characters.',
    max50: 'At most 50 characters.',
    usernameChars: 'Only letters, numbers and . _ - (no spaces).',
    invalidEmail: 'Invalid email address.',
    min8: 'At least 8 characters.',
    tooLong: 'Password too long.',
    mismatch: 'The two passwords do not match.',
    pageTitle: 'Registration',
    sentTitle: 'Request sent',
    sentBefore: 'The account ',
    sentMiddle: ' has been created and is ',
    sentPending: 'pending',
    sentAfter:
      ': an administrator must approve it and assign your role (planner, operator or administrator). Once approved you can sign in with the password you chose.',
    goToLogin: 'Go to sign in',
    title: 'Create an account',
    subtitle: 'An administrator assigns the role when approving the request.',
    fullName: 'Full name',
    username: 'Username',
    usernameHint: 'Letters, numbers and . _ - ; at least 3 characters.',
    email: 'Email',
    password: 'Password',
    repeat: 'Repeat the password',
    submit: 'Send the request',
    haveAccount: 'Already have an account?',
    signIn: 'Sign in',
  },
  {
    fullNameRequired: 'Inserisci nome e cognome.',
    max120: 'Al massimo 120 caratteri.',
    min3: 'Almeno 3 caratteri.',
    max50: 'Al massimo 50 caratteri.',
    usernameChars: 'Solo lettere, numeri e . _ - (senza spazi).',
    invalidEmail: 'Indirizzo email non valido.',
    min8: 'Almeno 8 caratteri.',
    tooLong: 'Password troppo lunga.',
    mismatch: 'Le due password non coincidono.',
    pageTitle: 'Registrazione',
    sentTitle: 'Richiesta inviata',
    sentBefore: 'L’account ',
    sentMiddle: ' è stato creato ed è ',
    sentPending: 'in attesa',
    sentAfter:
      ': un amministratore deve approvarlo e assegnarti il ruolo (pianificatore, operatore o amministratore). Dopo l’approvazione potrai accedere con la password che hai scelto.',
    goToLogin: 'Vai all’accesso',
    title: 'Crea un account',
    subtitle: 'Il ruolo lo assegna un amministratore quando approva la richiesta.',
    fullName: 'Nome e cognome',
    username: 'Nome utente',
    usernameHint: 'Lettere, numeri e . _ - ; almeno 3 caratteri.',
    email: 'Email',
    password: 'Password',
    repeat: 'Ripeti la password',
    submit: 'Invia la richiesta',
    haveAccount: 'Hai già un account?',
    signIn: 'Accedi',
  },
)

/** Messaggio di validazione nella lingua corrente, letto quando il campo viene controllato */
const t = (key: keyof typeof messages.en) => ({ error: () => msg(messages)[key] })

/** Stesse regole del backend (RegisterRequest), con i messaggi nella lingua scelta */
const schema = z
  .object({
    fullName: z.string().trim().min(1, t('fullNameRequired')).max(120, t('max120')),
    username: z
      .string()
      .trim()
      .min(3, t('min3'))
      .max(50, t('max50'))
      .regex(/^[A-Za-z0-9._-]+$/, t('usernameChars')),
    email: z.string().trim().email(t('invalidEmail')).max(120),
    password: z
      .string()
      .min(8, t('min8'))
      // BCrypt usa al massimo 72 byte: le lettere accentate ne occupano due
      .refine((p) => new TextEncoder().encode(p).length <= 72, t('tooLong')),
    confirm: z.string(),
  })
  .refine((v) => v.confirm === v.password, {
    path: ['confirm'],
    ...t('mismatch'),
  })

type Values = z.infer<typeof schema>

/** Codici di conflitto del backend -> campo a cui si riferiscono */
const CONFLICT_FIELD: Record<string, FieldPath<Values>> = {
  DUPLICATE_USERNAME: 'username',
  DUPLICATE_EMAIL: 'email',
  PASSWORD_TOO_LONG: 'password',
}

/** /registrazione: chiunque può chiedere un account; lo approva un amministratore */
export function RegisterPage() {
  const { user } = useAuth()
  const m = useMessages(messages)
  const [sent, setSent] = useState<string | null>(null)
  const mutation = useMutation({ mutationFn: register })
  const {
    control,
    register: field,
    handleSubmit,
    setError,
    setFocus,
    formState: { errors },
  } = useForm<Values>({
    resolver: zodResolver(schema),
    defaultValues: { fullName: '', username: '', email: '', password: '', confirm: '' },
  })

  useEffect(() => setFocus('fullName'), [setFocus])

  if (user) return <Navigate to={homeOf(user)} replace />

  const onSubmit = (v: Values) =>
    mutation.mutate(
      {
        fullName: v.fullName.trim(),
        username: v.username.trim(),
        email: v.email.trim(),
        password: v.password,
      },
      {
        onSuccess: (res) => setSent(res.username),
        onError: (error) => {
          if (!(error instanceof ApiError)) return
          // Errori legati a un campo: sotto il campo, con il fuoco sul primo
          let first: FieldPath<Values> | null = null
          for (const e of error.errors) {
            const name = CONFLICT_FIELD[e.code] ?? (e.path as FieldPath<Values>)
            if (!name || !(name in schema.shape)) continue
            setError(name, { message: e.message })
            first ??= name
          }
          if (first) setFocus(first)
        },
      },
    )

  const passwordField = (name: 'password' | 'confirm', label: string, hint?: string) => (
    <FormField id={`reg-${name}`} label={label} hint={hint} error={errors[name]?.message}>
      {(aria) => (
        <Controller
          control={control}
          name={name}
          render={({ field: f }) => (
            <Password
              inputId={aria.id}
              inputRef={f.ref}
              value={f.value}
              onChange={(e) => f.onChange(e.target.value)}
              onBlur={f.onBlur}
              feedback={false}
              toggleMask
              autoComplete="new-password"
              invalid={aria['aria-invalid']}
              aria-describedby={aria['aria-describedby']}
              className={styles.password}
              inputClassName={styles.passwordInput}
            />
          )}
        />
      )}
    </FormField>
  )

  return (
    <div className={styles.page}>
      <title>{`${m.pageTitle} · FlowSync`}</title>
      <LanguageSwitch className={styles.language} />
      <main className={styles.card}>
        <Logo />
        {sent ? (
          <div className={styles.sent} role="status">
            <h1 className={styles.title}>{m.sentTitle}</h1>
            <p>
              {m.sentBefore}
              <strong>{sent}</strong>
              {m.sentMiddle}
              <strong>{m.sentPending}</strong>
              {m.sentAfter}
            </p>
            <Link to="/login" className={`p-button ${styles.submit}`}>
              {m.goToLogin}
            </Link>
          </div>
        ) : (
          <>
            <div>
              <h1 className={styles.title}>{m.title}</h1>
              <p className={styles.subtitle}>{m.subtitle}</p>
            </div>
            <form className={styles.form} onSubmit={handleSubmit(onSubmit)} noValidate>
              <FormField id="reg-fullName" label={m.fullName} error={errors.fullName?.message}>
                {(aria) => (
                  <InputText
                    {...aria}
                    invalid={aria['aria-invalid']}
                    autoComplete="name"
                    {...field('fullName')}
                  />
                )}
              </FormField>
              <FormField
                id="reg-username"
                label={m.username}
                hint={m.usernameHint}
                error={errors.username?.message}
              >
                {(aria) => (
                  <InputText
                    {...aria}
                    invalid={aria['aria-invalid']}
                    autoComplete="username"
                    autoCapitalize="none"
                    spellCheck={false}
                    {...field('username')}
                  />
                )}
              </FormField>
              <FormField id="reg-email" label={m.email} error={errors.email?.message}>
                {(aria) => (
                  <InputText
                    {...aria}
                    type="email"
                    invalid={aria['aria-invalid']}
                    autoComplete="email"
                    {...field('email')}
                  />
                )}
              </FormField>
              {passwordField('password', m.password, m.min8)}
              {passwordField('confirm', m.repeat)}

              {mutation.isError &&
                !(
                  mutation.error instanceof ApiError &&
                  mutation.error.errors.some(
                    (e) => CONFLICT_FIELD[e.code] || (e.path && e.path in schema.shape),
                  )
                ) && (
                  <p className={styles.error} role="alert">
                    <i className="pi pi-exclamation-circle" aria-hidden="true" />{' '}
                    {errorMessage(mutation.error)}
                  </p>
                )}

              <Button
                type="submit"
                label={m.submit}
                loading={mutation.isPending}
                className={styles.submit}
              />
            </form>
            <p className={styles.footnote}>
              {m.haveAccount} <Link to="/login">{m.signIn}</Link>.
            </p>
          </>
        )}
      </main>
    </div>
  )
}
