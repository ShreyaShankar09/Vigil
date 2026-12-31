import { describe, expect, it } from 'vitest'
import { formatSubstanceLabel, supportedSubstancesForReagent } from '@/lib/drug-results'

describe('supportedSubstancesForReagent', () => {
  it('returns only drug or pharmaceutical classes supported by the selected reagent', () => {
    const duquenoisSubstances = supportedSubstancesForReagent('duquenois_levine_modified')

    expect(duquenoisSubstances).toContain('thc_cannabis')
    expect(duquenoisSubstances).not.toContain('nutmeg_extract')
    expect(duquenoisSubstances).not.toContain('no_reaction')
    expect(duquenoisSubstances).not.toContain('partial')
    expect(duquenoisSubstances).not.toContain('unreadable')
  })

  it('formats reagent class identifiers for dropdown display', () => {
    expect(formatSubstanceLabel('d_methamphetamine')).toBe('D-Methamphetamine')
    expect(formatSubstanceLabel('thc_cannabis')).toBe('THC Cannabis')
  })
})
