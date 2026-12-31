import type { LucideIcon } from 'lucide-react'
import { createContext, useCallback, useContext, useState, type ReactNode } from 'react'
import { CheckCircle2, XCircle, Info, X } from 'lucide-react'
import { cn } from '@/lib/utils'
import { useI18n } from '@/lib/i18n'

export function EmptyState({
  icon: Icon,
  title,
  body,
  action,
}: {
  icon: LucideIcon
  title: string
  body: string
  action?: ReactNode
}) {
  return (
    <div className="flex flex-col items-center justify-center rounded-2xl border border-dashed border-line-700 px-6 py-14 text-center shadow-card">
      <Icon className="h-12 w-12 text-mist-700" />
      <p className="mt-4 text-xl font-semibold text-mist-100">{title}</p>
      <p className="mt-2 max-w-sm text-base text-mist-500">{body}</p>
      {action && <div className="mt-4">{action}</div>}
    </div>
  )
}

// --- Toasts ---

interface ToastItem {
  id: number
  message: string
  variant: 'success' | 'error' | 'info'
}

interface ToastContextValue {
  push: (message: string, variant?: ToastItem['variant']) => void
}

const ToastContext = createContext<ToastContextValue | null>(null)

export function ToastProvider({ children }: { children: ReactNode }) {
  const [toasts, setToasts] = useState<ToastItem[]>([])
  const { t } = useI18n()

  const push = useCallback((message: string, variant: ToastItem['variant'] = 'info') => {
    const id = Date.now() + Math.random()
    setToasts((prev) => [...prev, { id, message, variant }])
    setTimeout(() => {
      setToasts((prev) => prev.filter((t) => t.id !== id))
    }, 3200)
  }, [])

  const dismiss = (id: number) => setToasts((prev) => prev.filter((t) => t.id !== id))

  const icons = { success: CheckCircle2, error: XCircle, info: Info }
  const colors = {
    success: 'border-verified-500/40 text-verified-400',
    error: 'border-evidence-500/40 text-evidence-400',
    info: 'border-signal-500/40 text-signal-400',
  }

  return (
    <ToastContext.Provider value={{ push }}>
      {children}
      <div className="pointer-events-none fixed bottom-20 left-1/2 z-50 flex w-full max-w-sm -translate-x-1/2 flex-col gap-2 px-4 md:bottom-6">
        {toasts.map((item) => {
          const Icon = icons[item.variant]
          return (
            <div
              key={item.id}
              className={cn(
                'pointer-events-auto flex min-h-14 items-center gap-3 rounded-2xl border bg-ink-700/95 px-5 py-4 text-base text-mist-100 shadow-elevated backdrop-blur animate-fade-in-up',
                colors[item.variant]
              )}
            >
              <Icon className="h-6 w-6 shrink-0" />
              <span className="flex-1">{item.message}</span>
              <button type="button" aria-label={t('common.dismiss')} onClick={() => dismiss(item.id)} className="flex h-12 w-12 items-center justify-center rounded-2xl text-mist-700 hover:bg-ink-600 hover:text-mist-300">
                <X className="h-6 w-6" />
              </button>
            </div>
          )
        })}
      </div>
    </ToastContext.Provider>
  )
}

export function useToast() {
  const ctx = useContext(ToastContext)
  if (!ctx) throw new Error('useToast must be used within ToastProvider')
  return ctx
}

