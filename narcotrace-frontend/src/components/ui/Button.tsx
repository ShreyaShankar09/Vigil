import type { ButtonHTMLAttributes } from 'react'
import { cn } from '@/lib/utils'

type Variant = 'primary' | 'secondary' | 'ghost' | 'danger' | 'outline'
type Size = 'sm' | 'md' | 'lg'

const variantClasses: Record<Variant, string> = {
  primary: 'bg-accent-500 text-white shadow-card hover:bg-accent-400 active:scale-[0.98] border border-accent-500',
  secondary: 'bg-ink-600 text-mist-100 hover:bg-line-700 border border-line-700',
  outline: 'bg-transparent text-mist-100 hover:bg-ink-600 border border-line-700',
  ghost: 'bg-transparent text-mist-300 hover:bg-ink-600 border border-transparent',
  danger: 'bg-evidence-950 text-evidence-400 hover:bg-evidence-950/70 border border-evidence-500/40',
}

const sizeClasses: Record<Size, string> = {
  sm: 'h-10 px-3 text-sm',
  md: 'h-10 px-4 text-base',
  lg: 'h-10 px-5 text-base',
}

export function Button({
  variant = 'primary',
  size = 'md',
  className,
  ...props
}: ButtonHTMLAttributes<HTMLButtonElement> & { variant?: Variant; size?: Size }) {
  return (
    <button
      className={cn(
        'inline-flex items-center justify-center gap-2 rounded-lg font-semibold transition-all duration-180 disabled:cursor-not-allowed disabled:opacity-40',
        variantClasses[variant],
        sizeClasses[size],
        className
      )}
      {...props}
    />
  )
}
