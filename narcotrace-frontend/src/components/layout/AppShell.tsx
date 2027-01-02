import type { ReactNode } from 'react'
import { Sidebar } from './Sidebar'
import { MobileBottomNav } from './MobileBottomNav'
import { TopBar } from './TopBar'
import { SyntheticDemoBanner } from '@/components/ui/SyntheticDemoBanner'

export function AppShell({
  title,
  subtitle,
  children,
}: {
  title: ReactNode
  subtitle?: ReactNode
  children: ReactNode
}) {
  return (
    <div className="flex min-h-screen bg-ink-900 pt-7">
      <SyntheticDemoBanner />
      <Sidebar />
      <div className="flex min-w-0 flex-1 flex-col">
        <TopBar title={title} subtitle={subtitle} />
        <main className="flex-1 px-4 pb-20 pt-4 md:px-6 md:pb-6">{children}</main>
      </div>
      <MobileBottomNav />
    </div>
  )
}
