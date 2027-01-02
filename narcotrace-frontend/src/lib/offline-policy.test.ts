import { describe, expect, it } from 'vitest'
import type { KitInfo } from '@/types'
import { decideOffline } from '@/lib/offline-policy'

const cocaineKit: KitInfo = {
  id: 'KIT-COC-04',
  reagent: 'Modified Scott',
  expected: ['Cocaine'],
  expected_colors: { blue: 'Cocaine' },
  ambiguous_colors: {},
  chart_verified: false,
  read_window_s: null,
}

describe('offline kit policy', () => {
  it('only treats a chart-expected colour as positive when the reference card is found', () => {
    expect(decideOffline(cocaineKit, 'blue', 0.9, true, 'ok').verdict).toBe('positive')
    expect(decideOffline(cocaineKit, 'blue', 0.9, false, 'ok')).toMatchObject({
      verdict: 'inconclusive',
      reasons: [{ code: 'CARD_NOT_FOUND' }],
    })
  })

  it('never treats an unexpected colour as negative', () => {
    expect(decideOffline(cocaineKit, 'purple', 0.95, true, 'ok')).toMatchObject({
      verdict: 'inconclusive',
      reasons: [{ code: 'COLOR_NOT_EXPECTED' }],
    })
  })

  it('keeps the no-reaction confirmation warning on negative results', () => {
    expect(decideOffline(cocaineKit, 'no_reaction', 0.9, true, 'ok')).toMatchObject({
      verdict: 'negative',
      reasons: [{ code: 'NO_REACTION_CONFIRMATION_REQUIRED' }],
    })
  })

  it('forces a result inconclusive after the kit reading window', () => {
    const kit = { ...cocaineKit, read_window_s: 60 }
    expect(decideOffline(kit, 'blue', 0.9, true, 'ok', 60, 61)).toMatchObject({
      verdict: 'inconclusive',
      reasons: [{ code: 'READ_WINDOW_EXCEEDED', read_window_s: 60 }],
    })
  })
})
