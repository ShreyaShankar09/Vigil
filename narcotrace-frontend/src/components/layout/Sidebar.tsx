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
    <aside className="hidden w-56 shrink-0 flex-col border-r border-line-800 bg-ink-800 md:flex">
      <div className="flex items-center gap-2 px-4 py-4">
        <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-accent-500/15 text-accent-400">
          <ScanFace className="h-5 w-5" />
        </div>
        <div>
          <p className="text-sm font-semibold leading-none text-mist-100">VIGIL</p>
          <p className="text-[11px] leading-none text-mist-700 mt-0.5">{t('nav.projectTag')}</p>
        </div>
      </div>

      <nav aria-label={t('nav.primary')} className="flex flex-1 flex-col gap-0.5 px-3">
        {items.map((item) => (
          <SideLink key={item.to} {...item} />
        ))}
      </nav>

      <div className="border-t border-line-800 px-4 py-3">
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
          'flex min-h-10 items-center gap-2 rounded-lg px-3 py-2 text-sm font-semibold',
          isActive ? 'bg-accent-500/15 text-accent-400 shadow-card' : 'text-mist-500 hover:bg-ink-600/60 hover:text-mist-300'
        )
      }
    >
      <Icon className="h-5 w-5" />
      {t(tk)}
    </NavLink>
  )
}
