import type { AnalysisNotice } from '@/types'
import type { TKey } from '@/lib/i18n'

const noticeKeys: Record<string, TKey> = {
  CARD_NOT_FOUND: 'analysis.reason.CARD_NOT_FOUND',
  EXPOSURE_DARK: 'analysis.reason.EXPOSURE_DARK',
  EXPOSURE_CLIPPED: 'analysis.reason.EXPOSURE_CLIPPED',
  TEST_REGION_UNREADABLE: 'analysis.reason.TEST_REGION_UNREADABLE',
  PARTIAL_REACTION: 'analysis.reason.PARTIAL_REACTION',
  LOW_CONFIDENCE: 'analysis.reason.LOW_CONFIDENCE',
  COLOR_AMBIGUOUS: 'analysis.reason.COLOR_AMBIGUOUS',
  COLOR_NOT_EXPECTED: 'analysis.reason.COLOR_NOT_EXPECTED',
  EXPOSURE_DIM: 'analysis.reason.EXPOSURE_DIM',
  EXPOSURE_BRIGHT: 'analysis.reason.EXPOSURE_BRIGHT',
  CALIBRATION_RESIDUAL_HIGH: 'analysis.reason.CALIBRATION_RESIDUAL_HIGH',
  READ_WINDOW_EXCEEDED: 'analysis.reason.READ_WINDOW_EXCEEDED',
  NO_REACTION_CONFIRMATION_REQUIRED: 'analysis.reason.NO_REACTION_CONFIRMATION_REQUIRED',
}

export function translateAnalysisNotice(
  notice: AnalysisNotice,
  translate: (key: TKey, params?: Record<string, string | number>) => string,
): string {
  const key = noticeKeys[notice.code] ?? 'analysis.reason.GENERIC'
  if (!noticeKeys[notice.code]) console.warn(`Unknown analysis notice code: ${notice.code}`)
  const params: Record<string, string | number> = {}
  for (const [name, value] of Object.entries(notice)) {
    if (typeof value !== 'string' && typeof value !== 'number') continue
    params[name] = name === 'min' && typeof value === 'number' ? `${Math.round(value * 100)}%` : value
  }
  if (!params.code) params.code = notice.code
  return translate(key, params)
}
