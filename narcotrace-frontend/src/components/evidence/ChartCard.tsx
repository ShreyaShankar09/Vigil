import type { ReactNode } from 'react'

export function ChartCard({ title, sub, children }: { title: string; sub?: string; children: ReactNode }) {
  return (
    <div className="rounded-2xl border border-line-800 bg-ink-700/50 p-5 shadow-card">
      <p className="text-xl font-bold text-mist-100">{title}</p>
      {sub && <p className="mt-1 text-sm text-mist-500">{sub}</p>}
      <div className="mt-3">{children}</div>
    </div>
  )
}
