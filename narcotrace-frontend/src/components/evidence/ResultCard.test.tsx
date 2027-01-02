import { render, screen } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'
import { ResultCard } from '@/components/evidence/ResultCard'
import type { EvidenceRecord } from '@/types'

vi.mock('@/lib/i18n', () => ({
  useI18n: () => ({
    t: (key: string) => key === 'analysis.reason.NO_REACTION_CONFIRMATION_REQUIRED'
      ? 'No reaction observed with this reagent. This does not rule out drugs. Send for lab confirmation.'
      : key,
  }),
}))

describe('ResultCard', () => {
  it('shows the lab-confirmation disclaimer for a negative no-reaction result', () => {
    const record: EvidenceRecord = {
      id: 'NT-20270102-TEST',
      caseId: 'NT-20270102-TEST',
      officerId: 'OFF-TEST',
      officerName: 'Test Officer',
      testKitId: 'KIT-COC-04',
      sampleType: 'Cocaine',
      verdict: 'negative',
      confidence: 85.7,
      reactionColor: 'No colour change',
      imageQuality: 'Excellent',
      modelVersion: 'narcotrace-cnn 0.2-synthetic-baseline',
      timestamp: '2027-01-02T00:00:00Z',
      location: '',
      lat: null,
      lng: null,
      gpsVerified: false,
      gpsAccuracyM: null,
      analysisStatus: 'complete',
      secondsSinceReagent: 10,
      deviceId: 'test',
      sha256: '0'.repeat(64),
      syncStatus: 'pending',
      custody: [],
      inconclusiveReasons: [{
        code: 'NO_REACTION_CONFIRMATION_REQUIRED',
      }],
    }

    render(<ResultCard record={record} />)

    expect(screen.getByText(
      'No reaction observed with this reagent. This does not rule out drugs. Send for lab confirmation.',
    )).toBeInTheDocument()
  })
})
