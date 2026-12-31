import { NavLink } from 'react-router-dom'
import { ScanFace } from 'lucide-react'
import { navigationForRole, type NavigationItem } from '@/lib/nav'
import { cn } from '@/lib/utils'
import { useAuth } from '@/lib/auth'
import { useI18n } from '@/lib/i18n'

export function Sidebar() {
  const { t } = useI18n()
  const { state } = useAuth()
  if (state.status !== 'authed') return null
  const items = navigationForRole(state.user.role)
  return (
    <aside className="hidden w-64 shrink-0 flex-col border-r border-line-800 bg-ink-800 md:flex">
      <div className="flex items-center gap-2 px-5 py-5">
        <div className="flex h-12 w-12 items-center justify-center rounded-2xl bg-accent-500/15 text-accent-400">
          <ScanFace className="h-6 w-6" />
        </div>
        <div>
          <p className="text-lg font-bold leading-tight text-mist-100">VIGIL</p>
          <p className="mt-1 text-sm leading-tight text-mist-700">{t('nav.projectTag')}</p>
        </div>
      </div>

      <nav aria-label={t('nav.primary')} className="flex flex-1 flex-col gap-0.5 px-3">
        {items.map((item) => (
          <SideLink key={item.to} {...item} />
        ))}
      </nav>

      <div className="border-t border-line-800 px-4 py-4">
        <p className="text-base font-medium text-mist-100">{state.user.name}</p>
        <p className="text-sm text-mist-700">{state.user.officerId} · {state.user.zone}</p>
      </div>
    </aside>
  )
}

function SideLink({ to, tk, icon: Icon }: NavigationItem) {
  const { t } = useI18n()
  return (
    <NavLink
      to={to}
      className={({ isActive }) =>
        cn(
          'flex min-h-12 items-center gap-3 rounded-2xl px-4 py-3 text-base font-semibold',
          isActive ? 'bg-accent-500/15 text-accent-400 shadow-card' : 'text-mist-500 hover:bg-ink-600/60 hover:text-mist-300'
        )
      }
    >
      <Icon className="h-6 w-6" />
      {t(tk)}
    </NavLink>
  )
}
