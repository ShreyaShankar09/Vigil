import { Link } from 'react-router-dom'
import { Bell, LogOut, Wifi, WifiOff } from 'lucide-react'
import { useAppData } from '@/lib/store'
import { cn } from '@/lib/utils'
import { useOnlineStatus } from '@/lib/use-online'
import { useI18n } from '@/lib/i18n'
import { LanguageSelector } from '@/components/ui/LanguageSelector'
import { useAuth } from '@/lib/auth'
import { Button } from '@/components/ui/Button'
import { useToast } from '@/components/ui/Feedback'
import type { ReactNode } from 'react'

export function TopBar({ title, subtitle }: { title: ReactNode; subtitle?: ReactNode }) {
  const { evidence } = useAppData()
  const { state, signOut } = useAuth()
  const { push } = useToast()
  const online = useOnlineStatus()
  const { t } = useI18n()
  const pendingCount = evidence.filter((e) => e.syncStatus === 'pending' || e.syncStatus === 'failed').length

  return (
    <header className="sticky top-0 z-30 flex min-h-20 items-center justify-between border-b border-line-800 bg-ink-900/90 px-4 py-3 backdrop-blur md:px-6">
      <div className="min-w-0">
        <h1 className="truncate text-xl font-bold text-mist-100 md:text-3xl">{title}</h1>
        {subtitle && <p className="truncate text-sm text-mist-500">{subtitle}</p>}
      </div>
      <div className="flex items-center gap-2.5">
        <LanguageSelector />
        <span
          className={cn(
            'hidden min-h-12 items-center gap-2 rounded-2xl border px-4 py-2 text-sm font-semibold sm:flex',
            online ? 'border-verified-500/30 text-verified-400' : 'border-caution-500/30 text-caution-400'
          )}
        >
          {online ? <Wifi className="h-6 w-6" /> : <WifiOff className="h-6 w-6" />}
          {online ? t('status.online') : t('status.offline')}
        </span>
        {state.status === 'authed' && state.user.role === 'zonal_admin' && (
          <Link to="/alerts" aria-label={t('nav.alerts')} className="relative flex h-12 w-12 items-center justify-center rounded-2xl border border-line-700 text-mist-300 hover:bg-ink-600">
            <Bell className="h-6 w-6" aria-hidden="true" />
            {pendingCount > 0 && (
              <span className="absolute -right-1 -top-1 flex h-6 min-w-6 items-center justify-center rounded-full bg-evidence-500 px-1 text-sm font-semibold text-white">
                {pendingCount}
              </span>
            )}
          </Link>
        )}
        <Button
          type="button"
          variant="ghost"
          size="sm"
          aria-label={t('auth.logout')}
          title={t('auth.logout')}
          onClick={() => {
            void signOut().then((success) => {
              if (!success) push(t('auth.logoutFailed'), 'error')
            }).catch(() => push(t('auth.logoutFailed'), 'error'))
          }}
        >
          <LogOut className="h-6 w-6" aria-hidden="true" />
        </Button>
      </div>
    </header>
  )
}

