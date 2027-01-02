import type { AnalysisNotice, AnalyzeResponse, KitInfo } from '@/types'

const CONFIDENCE_MIN = 0.7

export function decideOffline(
  kit: KitInfo,
  colour: string,
  confidence: number,
  cardFound: boolean,
  exposure: string,
  readWindowS: number | null = null,
  secondsSinceReagent: number | null = null,
): { verdict: AnalyzeResponse['verdict']; reasons: AnalysisNotice[] } {
  const reasons: AnalysisNotice[] = []
  if (!cardFound) reasons.push({ code: 'CARD_NOT_FOUND' })
  if (exposure === 'dark') reasons.push({ code: 'EXPOSURE_DARK' })
  if (exposure === 'clipped') reasons.push({ code: 'EXPOSURE_CLIPPED' })
  if (colour === 'unreadable') reasons.push({ code: 'TEST_REGION_UNREADABLE' })
  if (colour === 'partial') reasons.push({ code: 'PARTIAL_REACTION' })
  if (confidence < CONFIDENCE_MIN) reasons.push({ code: 'LOW_CONFIDENCE', min: CONFIDENCE_MIN })
  let verdict: AnalyzeResponse['verdict']
  if (reasons.length > 0) {
    verdict = 'inconclusive'
  } else if (kit.expected_colors[colour]) {
    verdict = 'positive'
  } else if (colour === 'no_reaction') {
    reasons.push({ code: 'NO_REACTION_CONFIRMATION_REQUIRED' })
    verdict = 'negative'
  } else {
    if (kit.ambiguous_colors[colour]) {
      reasons.push({ code: 'COLOR_AMBIGUOUS', color: colour, reagent: kit.reagent })
    } else {
      reasons.push({ code: 'COLOR_NOT_EXPECTED', color: colour, reagent: kit.reagent })
    }
    verdict = 'inconclusive'
  }
  if (
    readWindowS !== null
    && secondsSinceReagent !== null
    && secondsSinceReagent > readWindowS
  ) {
    verdict = 'inconclusive'
    reasons.push({ code: 'READ_WINDOW_EXCEEDED', read_window_s: readWindowS })
  }
  return { verdict, reasons }
}
