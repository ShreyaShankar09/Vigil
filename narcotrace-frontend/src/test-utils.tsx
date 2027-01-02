import type { ReactNode } from 'react'
import { render } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { ToastProvider } from '@/components/ui/Feedback'
import { AuthProvider } from '@/lib/auth'
import { LanguageProfileSync, LanguageProvider } from '@/lib/i18n'

export function renderWithProviders(
  children: ReactNode,
  initialEntries: string[] = ['/'],
) {
  return render(
    <MemoryRouter initialEntries={initialEntries}>
      <AuthProvider>
        <LanguageProvider>
          <ToastProvider>
            <LanguageProfileSync />
            {children}
          </ToastProvider>
        </LanguageProvider>
      </AuthProvider>
    </MemoryRouter>,
  )
}
