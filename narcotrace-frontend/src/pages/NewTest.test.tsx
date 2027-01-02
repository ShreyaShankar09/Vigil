import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'
import NewTest from '@/pages/NewTest'

vi.mock('@/components/layout/AppShell', () => ({
  AppShell: ({ children }: { children: React.ReactNode }) => <div>{children}</div>,
}))
vi.mock('@/lib/auth', () => ({
  useAuth: () => ({
    state: { status: 'authed', user: { officerId: 'OFF-TEST', name: 'Test Officer' } },
    signOut: vi.fn(),
  }),
}))
vi.mock('@/lib/store', () => ({ useAppData: () => ({ outbox: [] }) }))
vi.mock('@/lib/i18n', () => ({ useI18n: () => ({ t: (key: string) => key }) }))
vi.mock('@/lib/use-online', () => ({ useOnlineStatus: () => true }))
vi.mock('@/lib/api', () => ({
  ApiError: class ApiError extends Error {},
  analyzeImage: vi.fn(),
  apiHealthz: vi.fn(),
  apiListKits: vi.fn(async () => [
    {
      id: 'KIT-MARQUIS',
      reagent: 'Marquis',
      expected: ['MDMA', 'Amphetamine'],
      expected_colors: { purple_black: 'MDMA' },
      ambiguous_colors: {},
      chart_verified: false,
      read_window_s: 60,
    },
    {
      id: 'KIT-SCOTT',
      reagent: 'Modified Scott',
      expected: ['Cocaine'],
      expected_colors: { blue: 'Cocaine' },
      ambiguous_colors: {},
      chart_verified: false,
      read_window_s: null,
    },
  ]),
}))
vi.mock('@/lib/custody', () => ({ appendCustodyEvent: vi.fn(), sha256Hex: vi.fn() }))
vi.mock('@/lib/gps', () => ({ captureGps: vi.fn() }))
vi.mock('@/lib/image-bytes', () => ({ imageBlobType: vi.fn() }))
vi.mock('@/lib/evidence-data', () => ({
  applyAnalysisResult: vi.fn(),
  newCaseId: () => 'NT-20270102-TEST',
  newEvidenceId: () => 'NT-2027-TEST',
}))
vi.mock('@/lib/outbox', () => ({
  getCachedKits: vi.fn(),
  putOutbox: vi.fn(),
  saveKits: vi.fn(),
}))
vi.mock('@/lib/sync-worker', () => ({ processEvidenceOutbox: vi.fn() }))

describe('NewTest kit-first identification', () => {
  it('keeps sample type disabled until kit selection and resets it when the kit changes', async () => {
    const user = userEvent.setup()
    render(<NewTest />)

    const kitSelect = screen.getByRole('combobox', { name: 'test.capture.kit' })
    const sampleSelect = screen.getByRole('combobox', {
      name: 'test.capture.sampleType — test.capture.officerDeclared',
    })

    expect(sampleSelect).toBeDisabled()
    expect(within(sampleSelect).getByRole('option', { name: 'test.capture.selectKitFirst' })).toBeInTheDocument()

    await waitFor(() => expect(screen.getByRole('option', { name: /KIT-MARQUIS/ })).toBeInTheDocument())
    await user.selectOptions(kitSelect, 'KIT-MARQUIS')
    await waitFor(() => expect(sampleSelect).toBeEnabled())
    await user.selectOptions(sampleSelect, 'MDMA')
    expect(sampleSelect).toHaveValue('MDMA')

    await user.selectOptions(kitSelect, 'KIT-SCOTT')
    expect(sampleSelect).toHaveValue('')
    expect(screen.getByRole('option', { name: 'Cocaine' })).toBeInTheDocument()
  })
})
