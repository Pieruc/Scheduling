import { zodResolver } from '@hookform/resolvers/zod'
import { Button } from 'primereact/button'
import { InputText } from 'primereact/inputtext'
import { Password } from 'primereact/password'
import { useEffect, useState } from 'react'
import { Controller, useForm } from 'react-hook-form'
import { Link, Navigate, useLocation, useNavigate, type Location } from 'react-router'
import { z } from 'zod'
import { ApiError, errorMessage } from '@/api/errors'
import { FormField } from '@/components/FormField'
import { Logo } from '@/components/Logo'
import { defineMessages, msg, useMessages } from '@/i18n/core'
import { LanguageSwitch } from '@/i18n/LanguageSwitch'
import { isMocked } from '@/lib/mockMode'
import { useAuth } from './authContext'
import { can, homeOf } from './permissions'
import styles from './auth.module.css'

/** Login simulato dal mock: lì i campi vuoti entrano come pianificatore (scorciatoia di sviluppo) */
const MOCK_AUTH = isMocked('auth')

/** In sviluppo mostriamo gli account di prova (uguali nel mock e nel database di sviluppo) */
const DEV = import.meta.env.DEV

/**
 * Scorciatoia solo in sviluppo, anche con il backend vero: campi vuoti = account di prova.
 * Nome vuoto -> pianificatore, password vuota -> demo. In produzione i campi restano obbligatori.
 */
const devCredentials = (username: string, password: string) =>
  DEV && !MOCK_AUTH
    ? { username: username || 'pianificatore', password: password || 'demo' }
    : { username, password }

const messages = defineMessages(
  {
    usernameRequired: 'Enter your username.',
    passwordRequired: 'Enter your password.',
    wrongCredentials: 'Wrong username or password.',
    title: 'Sign in',
    subtitle: 'AI-assisted production scheduling',
    username: 'Username',
    password: 'Password',
    noAccount: 'No account yet?',
    register: 'Register',
    noAccountRest: ': an administrator will approve the request and assign your role.',
    testAccounts: 'Test accounts:',
    testPassword: 'password',
    testHint:
      'In development you can leave the password empty, or both fields to sign in as planner.',
  },
  {
    usernameRequired: 'Inserisci il nome utente.',
    passwordRequired: 'Inserisci la password.',
    wrongCredentials: 'Nome utente o password errati.',
    title: 'Accedi',
    subtitle: 'Pianificazione della produzione assistita da AI',
    username: 'Nome utente',
    password: 'Password',
    noAccount: 'Non hai un account?',
    register: 'Registrati',
    noAccountRest: ': un amministratore approverà la richiesta e ti assegnerà il ruolo.',
    testAccounts: 'Account di prova:',
    testPassword: 'password',
    testHint:
      'In sviluppo puoi lasciare vuota la password, o tutti e due i campi per entrare come pianificatore.',
  },
)

const schema =
  MOCK_AUTH || DEV
    ? z.object({ username: z.string().trim(), password: z.string() })
    : z.object({
        username: z
          .string()
          .trim()
          .min(1, { error: () => msg(messages).usernameRequired }),
        password: z.string().min(1, { error: () => msg(messages).passwordRequired }),
      })
type Values = z.infer<typeof schema>

/** Il motivo per cui il login non è riuscito, in parole (codici del backend, contratto A.1) */
function loginFailure(error: unknown) {
  if (error instanceof ApiError) {
    const code = error.errors[0]?.code
    if (code === 'ACCOUNT_PENDING' || code === 'ACCOUNT_DISABLED') return errorMessage(error)
    if (error.status === 401) return msg(messages).wrongCredentials
  }
  return errorMessage(error)
}

/** Mockup v2, schermata 0: /login. Login di prova, senza rinnovo del token */
export function LoginPage() {
  const { user, login } = useAuth()
  const navigate = useNavigate()
  const location = useLocation()
  const m = useMessages(messages)
  const from = (location.state as { from?: Location } | null)?.from
  const [failure, setFailure] = useState<string | null>(null)
  const {
    control,
    register,
    handleSubmit,
    setValue,
    setFocus,
    formState: { errors, isSubmitting },
  } = useForm<Values>({
    resolver: zodResolver(schema),
    defaultValues: { username: '', password: '' },
  })

  useEffect(() => setFocus('username'), [setFocus])

  if (user) return <Navigate to={homeOf(user)} replace />

  const onSubmit = async (v: Values) => {
    setFailure(null)
    try {
      const c = devCredentials(v.username, v.password)
      const logged = await login(c.username, c.password)
      // Si torna alla pagina richiesta, se il ruolo la permette
      const back = from && from.pathname !== '/login' ? from : null
      const allowed =
        back &&
        (back.pathname.startsWith('/operatore') ? can(logged, 'operator') : can(logged, 'office'))
      navigate(allowed ? back : homeOf(logged), { replace: true })
    } catch (error) {
      setFailure(loginFailure(error))
      setValue('password', '')
      setFocus('password')
    }
  }

  return (
    <div className={styles.page}>
      <title>{`${m.title} · FlowSync`}</title>
      <LanguageSwitch className={styles.language} />
      <main className={styles.card}>
        <Logo />
        <div>
          <h1 className={styles.title}>{m.title}</h1>
          <p className={styles.subtitle}>{m.subtitle}</p>
        </div>

        <form className={styles.form} onSubmit={handleSubmit(onSubmit)} noValidate>
          <FormField id="login-username" label={m.username} error={errors.username?.message}>
            {(aria) => (
              <InputText
                {...aria}
                invalid={aria['aria-invalid']}
                autoComplete="username"
                autoCapitalize="none"
                spellCheck={false}
                {...register('username')}
              />
            )}
          </FormField>
          <FormField id="login-password" label={m.password} error={errors.password?.message}>
            {(aria) => (
              <Controller
                control={control}
                name="password"
                render={({ field }) => (
                  <Password
                    inputId={aria.id}
                    inputRef={field.ref}
                    value={field.value}
                    onChange={(e) => field.onChange(e.target.value)}
                    onBlur={field.onBlur}
                    feedback={false}
                    toggleMask
                    autoComplete="current-password"
                    invalid={aria['aria-invalid']}
                    aria-describedby={aria['aria-describedby']}
                    className={styles.password}
                    inputClassName={styles.passwordInput}
                  />
                )}
              />
            )}
          </FormField>

          {failure && (
            <p className={styles.error} role="alert">
              <i className="pi pi-exclamation-circle" aria-hidden="true" /> {failure}
            </p>
          )}

          <Button type="submit" label={m.title} loading={isSubmitting} className={styles.submit} />
        </form>

        <p className={styles.footnote}>
          {m.noAccount} <Link to="/registrazione">{m.register}</Link>
          {m.noAccountRest}
        </p>

        {DEV && (
          <p className={styles.demo}>
            {m.testAccounts} <strong>pianificatore</strong>, <strong>operatore</strong>,{' '}
            <strong>amministratore</strong>, {m.testPassword} <strong>demo</strong>. {m.testHint}
          </p>
        )}
      </main>
    </div>
  )
}
