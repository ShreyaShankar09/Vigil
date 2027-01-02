import { render, screen } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'
import { SyntheticDemoBanner } from '@/components/ui/SyntheticDemoBanner'

vi.mock('@/lib/i18n', () => ({
  useI18n: () => ({ t: (key: string) => key }),
}))

describe('SyntheticDemoBanner', () => {
  it('displays the synthetic presumptive-data notice', () => {
    render(<SyntheticDemoBanner />)

    expect(screen.getByRole('note')).toHaveTextContent('common.syntheticDemoBanner')
  })
})
