import { useEffect, useRef, useState, type FormEvent } from 'react'
import { Link, Navigate, useLocation, useNavigate } from 'react-router-dom'
import { Eye, EyeOff, Fingerprint, ScanFace, ShieldCheck } from 'lucide-react'
import { Button } from '@/components/ui/Button'
import { LanguageSelector } from '@/components/ui/LanguageSelector'
import { SyntheticDemoBanner } from '@/components/ui/SyntheticDemoBanner'
import { useAuth } from '@/lib/auth'
import { ApiError } from '@/lib/api'
import { useI18n } from '@/lib/i18n'
import { homeForRole } from '@/lib/nav'
import { supportsPasskeys } from '@/lib/passkeys'

type LoginError = 'wrongCredentials' | 'lockedOut' | 'serverUnavailable' | 'expired' | 'disabled' | 'passkeyUnavailable' | 'generic'

function messageKey(error: LoginError) {
  return `login.error.${error}` as const
}

export default function Login() {
  const navigate = useNavigate()
  const location = useLocation()
  const { state: authState, initialServerUnavailable, signIn, signInWithPasskey } = useAuth()
  const { t } = useI18n()
  const [officerId, setOfficerId] = useState('')
  const [password, setPassword] = useState('')
  const [showPassword, setShowPassword] = useState(false)
  const [submitting, setSubmitting] = useState(false)
  const [passkeySubmitting, setPasskeySubmitting] = useState(false)
  const [error, setError] = useState<LoginError | null>(() =>
    location.search.includes('reason=expired') ? 'expired' : null,
  )
  const [retrySeconds, setRetrySeconds] = useState(0)
  const errorRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    if (retrySeconds <= 0) return
    const timer = window.setTimeout(() => setRetrySeconds((seconds) => Math.max(0, seconds - 1)), 1000)
    return () => window.clearTimeout(timer)
  }, [retrySeconds])

  const visibleError = error ?? (initialServerUnavailable ? 'serverUnavailable' : null)
  useEffect(() => {
    if (visibleError) errorRef.current?.focus()
  }, [visibleError])

  if (authState.status === 'authed') {
    const destination = authState.user.mustChangePassword
      ? '/change-password'
      : homeForRole(authState.user.role)
    return <Navigate to={destination} replace />
  }

  const submit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    if (submitting || retrySeconds > 0) return
    setError(null)
    setRetrySeconds(0)
    const submittedPassword = password
    setPassword('')
    setSubmitting(true)
    try {
      const user = await signIn(officerId.trim(), submittedPassword)
      navigate(user.mustChangePassword ? '/change-password' : homeForRole(user.role), { replace: true })
    } catch (caught) {
      if (caught instanceof ApiError) {
        if (caught.status === 401) setError('wrongCredentials')
        else if (caught.status === 403 && caught.code === 'ACCOUNT_DISABLED') setError('disabled')
        else if (caught.status === 429) {
          setError('lockedOut')
          setRetrySeconds(Math.max(1, caught.retryAfter ?? 60))
        } else if (caught.status === 0) setError('serverUnavailable')
        else setError('generic')
      } else {
        setError('generic')
      }
    } finally {
      setPassword('')
      setSubmitting(false)
    }
  }

  const submitWithPasskey = async () => {
    if (passkeySubmitting || retrySeconds > 0 || !officerId.trim()) return
    setError(null)
    setPasskeySubmitting(true)
    try {
      const user = await signInWithPasskey(officerId.trim())
      navigate(user.mustChangePassword ? '/change-password' : homeForRole(user.role), { replace: true })
    } catch (caught) {
      if (caught instanceof ApiError && caught.status === 429) {
        setError('lockedOut')
        setRetrySeconds(Math.max(1, caught.retryAfter ?? 60))
      } else if (caught instanceof ApiError && caught.code === 'PASSKEY_UNAVAILABLE') {
        setError('passkeyUnavailable')
      } else {
        setError('generic')
      }
    } finally {
      setPasskeySubmitting(false)
    }
  }

  const errorText = visibleError ? t(messageKey(visibleError)) : ''

  return (
    <main className="relative flex min-h-screen items-center justify-center overflow-x-hidden bg-ink-900 px-4 pb-8 pt-14">
      <SyntheticDemoBanner />
      <div className="fixed end-4 top-10 z-20"><LanguageSelector /></div>
      <div className="grid w-full max-w-[60rem] overflow-hidden rounded-xl border border-line-700 bg-ink-800 shadow-2xl shadow-black/30 md:grid-cols-[0.9fr_1.1fr]">
        <section className="relative hidden min-h-[540px] flex-col justify-between overflow-hidden bg-gradient-to-br from-ink-700 via-ink-800 to-ink-900 p-8 md:flex">
          <div className="pointer-events-none absolute -end-24 -top-20 h-80 w-80 rounded-full border border-signal-400/20" aria-hidden="true" />
          <div className="pointer-events-none absolute -end-12 -top-8 h-56 w-56 rounded-full border border-signal-400/20" aria-hidden="true" />
          <div className="relative flex items-center gap-4">
            <div className="flex h-12 w-12 items-center justify-center rounded-xl bg-evidence-500 text-white shadow-lg shadow-evidence-500/20">
              <ScanFace className="h-5 w-5" aria-hidden="true" />
            </div>
            <div>
              <h1 className="text-2xl font-bold tracking-[0.18em] text-mist-100">VIGIL</h1>
              <p className="text-sm text-mist-300">{t('login.subtitle')}</p>
            </div>
          </div>
          <div className="relative space-y-4">
            <div className="flex h-14 w-14 items-center justify-center rounded-xl border border-line-600 bg-ink-700/80 text-signal-400">
              <ShieldCheck className="h-5 w-5" aria-hidden="true" />
            </div>
            <p className="max-w-sm text-xl font-semibold leading-relaxed text-mist-100">{t('login.secureLogin')}</p>
          </div>
          <p className="relative text-sm text-mist-500">{t('nav.projectTag')}</p>
        </section>

        <section className="flex items-center px-5 py-8 sm:px-8 md:py-8">
          <div className="mx-auto w-full max-w-md">
            <div className="mb-6 flex items-center gap-3 md:hidden">
              <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-evidence-500 text-white">
                <ScanFace className="h-5 w-5" aria-hidden="true" />
              </div>
              <div>
                <h1 className="text-2xl font-bold tracking-[0.16em] text-mist-100">VIGIL</h1>
                <p className="text-sm text-mist-500">{t('login.subtitle')}</p>
              </div>
            </div>
            <div className="mb-5">
              <p className="mb-2 text-sm font-semibold uppercase tracking-[0.16em] text-signal-400">{t('login.secureLogin')}</p>
              <h2 className="text-2xl font-bold tracking-tight text-mist-100">{t('login.title')}</h2>
            </div>
            <form
              onSubmit={submit}
              aria-busy={submitting || passkeySubmitting || authState.status === 'loading'}
              className="space-y-4"
            >
          <div>
            <label htmlFor="officer-id" className="mb-1.5 block text-sm font-semibold text-mist-200">{t('login.officerId')}</label>
            <input
              id="officer-id"
              name="username"
              autoComplete="username"
              required
              value={officerId}
              onChange={(event) => setOfficerId(event.target.value)}
              className="h-10 w-full rounded-lg border border-line-700 bg-ink-900 px-3 text-base text-mist-100 outline-none transition focus:border-signal-500 focus:ring-2 focus:ring-signal-500/30"
            />
          </div>
          <div>
            <label htmlFor="password" className="mb-1.5 block text-sm font-semibold text-mist-200">{t('login.password')}</label>
            <div className="relative">
              <input
                id="password"
                name="password"
                type={showPassword ? 'text' : 'password'}
                autoComplete="current-password"
                required
                value={password}
                onChange={(event) => setPassword(event.target.value)}
                className="h-10 w-full rounded-lg border border-line-700 bg-ink-900 px-3 pe-12 text-base text-mist-100 outline-none transition focus:border-signal-500 focus:ring-2 focus:ring-signal-500/30"
              />
              <button
                type="button"
                aria-label={showPassword ? t('login.hidePassword') : t('login.showPassword')}
                aria-pressed={showPassword}
                onClick={() => setShowPassword((visible) => !visible)}
                className="absolute inset-y-0 end-0 flex w-10 items-center justify-center text-mist-400 hover:text-mist-100 focus:outline-none focus:ring-2 focus:ring-inset focus:ring-signal-500"
              >
                {showPassword
                  ? <EyeOff className="h-5 w-5" aria-hidden="true" />
                  : <Eye className="h-5 w-5" aria-hidden="true" />}
              </button>
            </div>
          </div>

          <div
            ref={errorRef}
            tabIndex={-1}
            className="min-h-12 rounded-md pt-1 text-sm text-caution-300 outline-none"
          >
            <p aria-live="assertive" aria-atomic="true">{errorText}</p>
            {visibleError === 'lockedOut' && (
              <p aria-live="off">{t('login.retryCountdown', { seconds: retrySeconds })}</p>
            )}
          </div>

          <Button
            type="submit"
            size="lg"
            className="w-full"
            disabled={submitting || passkeySubmitting || authState.status === 'loading' || retrySeconds > 0 || !officerId.trim() || !password}
          >
            {submitting
              ? t('login.signingIn')
              : authState.status === 'loading'
                ? t('auth.loading')
                : t('login.signIn')}
          </Button>
          {supportsPasskeys() && (
            <Button
              type="button"
              size="lg"
              variant="secondary"
              className="w-full"
              onClick={() => { void submitWithPasskey() }}
              disabled={submitting || passkeySubmitting || authState.status === 'loading' || retrySeconds > 0 || !officerId.trim()}
            >
              <Fingerprint className="h-4 w-4" aria-hidden="true" />
              {passkeySubmitting ? t('login.signingIn') : t('auth.profile.biometric')}
            </Button>
          )}
              <p className="border-t border-line-800 pt-4 text-center text-sm text-mist-300">
            {t('signup.loginPrompt')}{' '}
                <Link to="/signup" className="font-semibold text-signal-400 underline-offset-4 hover:text-signal-300 hover:underline">
                  {t('signup.link')}
                </Link>
              </p>
            </form>
          </div>
        </section>
      </div>
    </main>
  )
}
