import { describe, expect, it } from 'vitest'
import type { AnalyzeResponse, EvidenceRecord } from '@/types'
import { applyAnalysisResult } from '@/lib/evidence-data'

const record: EvidenceRecord = {
  id: 'NT-2026-TEST0001',
  caseId: 'CASE-1',
  officerId: 'OFF-1',
  officerName: 'Test Officer',
  testKitId: 'marquis',
  sampleType: 'powder',
  verdict: null,
  substance: null,
  confidence: null,
  reactionColor: null,
  imageQuality: null,
  modelVersion: null,
  timestamp: new Date(0).toISOString(),
  location: '',
  lat: null,
  lng: null,
  gpsVerified: false,
  gpsAccuracyM: null,
  analysisStatus: 'awaiting_analysis',
  secondsSinceReagent: null,
  deviceId: 'test',
  sha256: '0'.repeat(64),
  syncStatus: 'pending',
  custody: [],
}

const response: AnalyzeResponse = {
  verdict: 'positive',
  substance: 'd_methamphetamine',
  reaction_color: 'deep reddish orange',
  reasons: [],
  warnings: [],
  colour_class: 'd_methamphetamine',
  predicted_class: 'd_methamphetamine',
  presumptive_group: 'A5_G06',
  candidates: ['d_methamphetamine'],
  reagent_id: 'A5',
  confidence: 96,
  probs: { d_methamphetamine: 0.96 },
  kit: {
    id: 'marquis',
    reagent: 'marquis',
    reagent_id: 'A5',
    classes: ['d_methamphetamine'],
    chart_verified: false,
    read_window_s: null,
    note: '',
  },
  calibration: {
    card_found: true,
    exposure: 'ok',
    cast: 'neutral',
    cct_k: null,
    delta_e_before: null,
    delta_e_after: null,
    bbox: null,
  },
  images: { raw: '', calibrated: '' },
  model: {
    name: 'mobilenetv3_small',
    version: 'legacy-compatible-version',
    model_version: 'narco-drug-2026-01',
    status: 'synthetic',
  },
}

describe('applyAnalysisResult', () => {
  it('stores the reagent group, its candidates, and the canonical model version', () => {
    const result = applyAnalysisResult(record, response)

    expect(result.reagentId).toBe('A5')
    expect(result.presumptiveGroup).toBe('A5_G06')
    expect(result.candidates).toEqual(['d_methamphetamine'])
    expect(result.analysis?.candidates).toEqual(['d_methamphetamine'])
    expect(result.modelVersion).toBe('narco-drug-2026-01')
  })
})
