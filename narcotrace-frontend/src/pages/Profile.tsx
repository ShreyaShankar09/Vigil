import { useEffect, useState } from 'react'
import { Fingerprint, Lock, LogOut, ShieldAlert, ShieldCheck, Timer, Trash2, User } from 'lucide-react'
import { AppShell } from '@/components/layout/AppShell'
import { Button } from '@/components/ui/Button'
import { useToast } from '@/components/ui/Feedback'
import { useAuth } from '@/lib/auth'
import { roleTranslationKeys, useI18n } from '@/lib/i18n'
import { LanguageSelector } from '@/components/ui/LanguageSelector'
import { apiDeletePasskey, apiGetPasskeys, type PasskeyRecord } from '@/lib/api'
import { registerPasskey, supportsPasskeys } from '@/lib/passkeys'
import { supportsOfflinePhotoEncryption } from '@/lib/outbox'

export default function Profile() {
  const { state, signOut } = useAuth()
  const { t } = useI18n()
  const { push } = useToast()
  const [passkeys, setPasskeys] = useState<PasskeyRecord[] | null>(null)
  const [passkeyBusy, setPasskeyBusy] = useState(false)

  const refreshPasskeys = async () => {
    try {
      setPasskeys(await apiGetPasskeys())
    } catch {
      setPasskeys(null)
    }
  }

  useEffect(() => {
    void refreshPasskeys()
  }, [])

  const handleLogout = async () => {
    try {
      if (!await signOut()) push(t('auth.logoutFailed'), 'error')
    } catch {
      push(t('auth.logoutFailed'), 'error')
    }
  }

  const handleLock = () => {
    void signOut().then((succeeded) => {
      if (!succeeded) push(t('auth.logoutFailed'), 'error')
    }).catch(() => push(t('auth.logoutFailed'), 'error'))
  }

  const handleRegisterPasskey = async () => {
    if (passkeyBusy) return
    setPasskeyBusy(true)
    try {
      await registerPasskey()
      await refreshPasskeys()
      push(t('auth.profile.passkeyAdded'), 'success')
    } catch {
      push(t('auth.profile.passkeyFailed'), 'error')
    } finally {
      setPasskeyBusy(false)
    }
  }

  const handleRemovePasskey = async (credentialId: string) => {
    if (passkeyBusy || !window.confirm(t('auth.profile.removePasskeyConfirm'))) return
    setPasskeyBusy(true)
    try {
      await apiDeletePasskey(credentialId)
      await refreshPasskeys()
    } catch {
      push(t('auth.profile.passkeyFailed'), 'error')
    } finally {
      setPasskeyBusy(false)
    }
  }

  if (state.status !== 'authed') return null

  return (
    <AppShell title={t('nav.profile')}>
      <div className="mx-auto flex max-w-md flex-col gap-4">
        <div className="flex items-center gap-4 rounded-lg border border-line-800 bg-ink-700/40 p-4">
          <div className="flex h-14 w-14 items-center justify-center rounded-full bg-ink-600 text-mist-300">
            <User className="h-6 w-6" />
          </div>
          <div>
            <p className="text-sm font-semibold text-mist-100">{state.user.name}</p>
            <p className="text-xs text-mist-500">{state.user.officerId} · {t(roleTranslationKeys[state.user.role])}</p>
          </div>
        </div>

        <div className="rounded-lg border border-line-800 bg-ink-700/40 p-4">
          <p className="mb-2.5 text-sm font-semibold text-mist-100">{t('auth.profile.assignment')}</p>
          <dl className="grid grid-cols-2 gap-3 text-sm">
            <div>
              <dt className="text-xs text-mist-700">{t('auth.profile.zone')}</dt>
              <dd className="mt-0.5 font-medium text-mist-100">{state.user.zone || t('security.unavailable')}</dd>
            </div>
            <div>
              <dt className="text-xs text-mist-700">{t('admin.role')}</dt>
              <dd className="mt-0.5 font-mono font-medium text-mist-100">{t(roleTranslationKeys[state.user.role])}</dd>
            </div>
          </dl>
        </div>

        <div className="rounded-lg border border-line-800 bg-ink-700/40 p-4">
          <p className="mb-2.5 text-sm font-semibold text-mist-100">{t('auth.profile.security')}</p>
          <div className="flex items-center justify-between border-b border-line-800 py-2.5">
            <span className="flex items-center gap-2 text-sm text-mist-300"><Fingerprint className="h-4 w-4 text-mist-700" />{t('auth.profile.passkey')}</span>
            {passkeys === null
              ? <span className="text-sm text-mist-500">{t('security.unavailable')}</span>
              : passkeys.length > 0
                ? <ShieldCheck className="h-4 w-4 text-verified-400" aria-label={t('auth.profile.passkeyReady')} />
                : <ShieldAlert className="h-4 w-4 text-caution-400" aria-label={t('auth.profile.passkeyNotConfigured')} />}
          </div>
          <div className="flex flex-col gap-2 border-b border-line-800 py-2.5">
            {passkeys === null
              ? <span className="text-xs text-mist-500">{t('security.unavailable')}</span>
              : passkeys.length > 0
                ? passkeys.map((passkey) => (
                  <div key={passkey.credential_id} className="flex items-center justify-between gap-2 text-xs text-mist-400">
                    <span>{t('auth.profile.passkeyReady')}</span>
                    <button
                      type="button"
                      aria-label={t('auth.profile.removePasskey')}
                      disabled={passkeyBusy}
                      onClick={() => { void handleRemovePasskey(passkey.credential_id) }}
                      className="rounded p-1 text-mist-400 hover:text-caution-300 disabled:opacity-50"
                    >
                      <Trash2 className="h-4 w-4" aria-hidden="true" />
                    </button>
                  </div>
                ))
                : <span className="text-xs text-mist-500">{t('auth.profile.passkeyNotConfigured')}</span>}
            <button
              type="button"
              onClick={() => { void handleRegisterPasskey() }}
              disabled={!supportsPasskeys() || passkeyBusy}
              className="self-start rounded text-xs font-semibold text-signal-400 underline-offset-4 hover:underline disabled:text-mist-600"
            >
              {t('auth.profile.addPasskey')}
            </button>
          </div>
          <div className="flex items-center justify-between border-b border-line-800 py-2.5">
            <span className="flex items-center gap-2 text-sm text-mist-300"><Lock className="h-4 w-4 text-mist-700" />{t('auth.profile.offlinePhotoEncryption')}</span>
            {supportsOfflinePhotoEncryption()
              ? <ShieldCheck className="h-4 w-4 text-verified-400" aria-label={t('auth.profile.encryptionActive')} />
              : <ShieldAlert className="h-4 w-4 text-caution-400" aria-label={t('security.unavailable')} />}
          </div>
          <p className="border-b border-line-800 py-2 text-xs text-mist-500">{t('auth.profile.encryptionActive')}</p>
          <div className="flex items-center justify-between py-2.5">
            <span className="flex items-center gap-2 text-sm text-mist-300"><Timer className="h-4 w-4 text-mist-700" />{t('auth.profile.sessionTimeout')}</span>
            <span className="text-sm text-mist-500">{t('auth.profile.minutes', { count: 5 })}</span>
          </div>
        </div>

        <div className="flex items-center justify-between rounded-lg border border-line-800 bg-ink-700/40 p-4">
          <span className="text-sm font-semibold text-mist-100">{t('profile.language')}</span>
          <LanguageSelector />
        </div>

        <Button variant="secondary" size="lg" onClick={handleLock}>
          <Lock className="h-4 w-4" />
          {t('auth.profile.lockApplication')}
        </Button>
        <Button variant="danger" size="lg" onClick={handleLogout}>
          <LogOut className="h-4 w-4" />
          {t('auth.logout')}
        </Button>
      </div>
    </AppShell>
  )
}
