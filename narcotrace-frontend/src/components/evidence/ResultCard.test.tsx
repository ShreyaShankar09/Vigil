import { render, screen } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'
import { ResultCard } from '@/components/evidence/ResultCard'
import type { AnalysisSummary, EvidenceRecord } from '@/types'

vi.mock('@/lib/i18n', () => ({
  useI18n: () => ({
    t: (key: string) => key === 'analysis.reason.NO_REACTION_CONFIRMATION_REQUIRED'
      ? 'No reaction observed with this reagent. This does not rule out drugs. Send for lab confirmation.'
      : key,
  }),
}))

describe('ResultCard', () => {
  const record: EvidenceRecord = {
    id: 'NT-20270102-TEST',
    caseId: 'NT-20270102-TEST',
    officerId: 'OFF-TEST',
    officerName: 'Test Officer',
    testKitId: 'KIT-MARQUIS-01',
    sampleType: 'Officer-declared',
    verdict: 'positive',
    confidence: 85,
    reactionColor: 'Purple-black',
    imageQuality: 'Good',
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
    analysis: {
      modelStatus: 'synthetic',
      colourClass: 'purple_black',
      probs: {},
      reagent: 'Marquis',
      chartVerified: false,
      readWindowS: 60,
      cardFound: true,
      exposure: 'ok',
      cast: 'neutral',
      cctK: null,
      deltaEBefore: null,
      deltaEAfter: null,
      warnings: [],
      candidateMatches: [{
        substance: 'codeine',
        kind: 'drug_or_pharmaceutical',
        match: 'close',
        colour_distance: 13,
        printed_colour: 'very dark purple',
      }, {
        substance: 'd_methamphetamine',
        kind: 'drug_or_pharmaceutical',
        match: 'approximate',
        colour_distance: 30,
        printed_colour: 'deep reddish orange',
      }],
    },
  }

  it('shows the lab-confirmation disclaimer for a negative no-reaction result', () => {
    render(<ResultCard record={{
      ...record,
      testKitId: 'KIT-COC-04',
      sampleType: 'Cocaine',
      verdict: 'negative',
      confidence: 85.7,
      reactionColor: 'No colour change',
      imageQuality: 'Excellent',
      inconclusiveReasons: [{ code: 'NO_REACTION_CONFIRMATION_REQUIRED' }],
    }} />)

    expect(screen.getByText(
      'No reaction observed with this reagent. This does not rule out drugs. Send for lab confirmation.',
    )).toBeInTheDocument()
  })

  it('shows kit colour candidates and the confirmatory disclaimer only as presumptive', () => {
    render(<ResultCard record={record} />)

    expect(screen.getByText('result.candidatesHeading')).toBeInTheDocument()
    expect(screen.getByText('Codeine')).toBeInTheDocument()
    expect(screen.getByText('D Methamphetamine')).toBeInTheDocument()
    expect(screen.getByText('result.approximateMatch')).toBeInTheDocument()
    expect(screen.getByText('test.capture.screeningDisclaimer')).toBeInTheDocument()
  })

  it.each([
    { verdict: 'positive' as const, confidence: 69, colourClass: 'purple_black' },
    { verdict: 'inconclusive' as const, confidence: 85, colourClass: 'purple_black' },
    { verdict: 'positive' as const, confidence: 85, colourClass: 'unreadable' },
    { verdict: 'positive' as const, confidence: 85, colourClass: 'no_reaction' },
  ])('does not list candidates for $verdict, $confidence% confidence, $colourClass', ({ verdict, confidence, colourClass }) => {
    const analysis: AnalysisSummary = { ...record.analysis!, colourClass }
    render(<ResultCard record={{ ...record, verdict, confidence, analysis }} />)

    expect(screen.queryByText('result.candidatesHeading')).not.toBeInTheDocument()
    expect(screen.queryByText('Codeine')).not.toBeInTheDocument()
  })
})
