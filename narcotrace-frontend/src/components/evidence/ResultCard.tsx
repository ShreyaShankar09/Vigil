import { AlertTriangle, CheckCircle2, HelpCircle } from 'lucide-react'
import type { EvidenceRecord } from '@/types'
import { ConfidenceMeter } from '@/components/ui/ConfidenceMeter'
import { cn, formatNumber } from '@/lib/utils'
import { useI18n } from '@/lib/i18n'
import { translateAnalysisNotice } from '@/lib/analysis-notices'

const verdictStyle = {
  positive: { classes: 'border-evidence-500/40 bg-evidence-950', text: 'text-evidence-400', Icon: AlertTriangle },
  negative: { classes: 'border-verified-500/40 bg-verified-950', text: 'text-verified-400', Icon: CheckCircle2 },
  inconclusive: { classes: 'border-caution-500/40 bg-caution-950', text: 'text-caution-400', Icon: HelpCircle },
}

export function ResultCard({ record }: { record: EvidenceRecord }) {
  const { t } = useI18n()
  if (record.verdict === null || record.confidence === null) {
    return (
      <div className="space-y-4">
        <p className="rounded-2xl border border-caution-500/30 p-5 text-base text-caution-400">{t('evidence.notYetAnalysed')}</p>
        <p className="rounded-2xl bg-ink-900/50 p-4 text-base font-semibold text-mist-500">
          {t('test.capture.screeningDisclaimer')}
        </p>
      </div>
    )
  }
  const style = verdictStyle[record.verdict]

  return (
    <div className={cn('rounded-2xl border p-5 shadow-elevated', style.classes)}>
      <div className="flex items-center justify-between gap-4">
        <div className="flex items-center gap-3">
          <style.Icon className={cn('h-10 w-10', style.text)} />
          <p className={cn('text-3xl font-bold tracking-tight', style.text)}>{t(`result.${record.verdict}Caps`)}</p>
        </div>
        <div
          role="img"
          aria-label={`${t('result.aiConfidence')}: ${formatNumber(record.confidence, 1)}%`}
          className="flex h-24 w-24 shrink-0 items-center justify-center rounded-full bg-ink-900/60 text-center"
          style={{ backgroundImage: `conic-gradient(${record.verdict === 'positive' ? '#dc2626' : record.verdict === 'negative' ? '#16a34a' : '#d97706'} ${record.confidence * 3.6}deg, #263440 0deg)` }}
        >
          <div className="flex h-[72px] w-[72px] items-center justify-center rounded-full bg-ink-900">
            <span className="text-xl font-bold tabular text-mist-100">{formatNumber(record.confidence, 0)}%</span>
          </div>
        </div>
      </div>

      {record.presumptiveGroup ? (
        <div className="mt-3 rounded-2xl border border-line-800 bg-ink-900/40 p-4">
          <p className="text-base font-semibold text-mist-300">{t('result.presumptiveGroup')}</p>
          <p dir="ltr" className="mt-1 text-xl font-bold text-mist-100">{record.presumptiveGroup}</p>
          {!!record.candidates?.length && (
            <>
              <p className="mt-3 text-base font-semibold text-mist-300">{t('result.consistentWith')}</p>
              <ul className="mt-1 list-inside list-disc text-lg text-mist-100">
                {record.candidates.map((candidate) => <li key={candidate}>{candidate}</li>)}
              </ul>
            </>
          )}
        </div>
      ) : record.substance ? (
        <p className="mt-2 text-lg text-mist-300">{record.substance}</p>
      ) : null}

      <div className="mt-4">
        <ConfidenceMeter value={record.confidence} verdict={record.verdict} />
      </div>

      {record.verdict === 'inconclusive' && record.inconclusiveReasons && (
        <div className="mt-4 rounded-md border border-caution-500/30 bg-ink-900/40 p-3">
          <p className="text-base font-medium text-caution-400">{t('test.capture.reasons')}</p>
          <ul className="mt-1 list-inside list-disc text-base text-mist-300">
            {record.inconclusiveReasons.map((r) => (
              <li key={`${r.code}-${JSON.stringify(r)}`}>{translateAnalysisNotice(r, t)}</li>
            ))}
          </ul>
        </div>
      )}

      <dl className="mt-4 grid grid-cols-1 gap-y-3 border-t border-line-800/70 pt-4 text-base sm:grid-cols-2">
        <Row label={t('result.testKit')} value={record.testKitId} mono />
        <Row label={t('result.reactionDetected')} value={record.reactionColor ?? ''} />
        <Row label={t('result.imageQuality')} value={record.imageQuality ?? ''} />
        {record.analysis && (
          <Row
            label={t('result.calibrationError')}
            value={record.analysis.deltaEAfter != null ? t('test.capture.deltaEAfter', { after: formatNumber(record.analysis.deltaEAfter, 1), before: record.analysis.deltaEBefore == null ? '—' : formatNumber(record.analysis.deltaEBefore, 1) }) : t('result.notCalibrated')}
          />
        )}
        {record.analysis && <Row label={t('result.reagent')} value={record.analysis.reagent} />}
        <Row label={t('result.analysisModel')} value={record.modelVersion ?? ''} mono />
      </dl>

      {record.analysis && (
        <div className="mt-4 space-y-2 rounded-2xl border border-caution-500/30 bg-ink-900/40 p-4 text-base text-caution-400">
          <p>{record.analysis.modelStatus}.</p>
          {record.analysis.warnings.map((warning, index) => (
            <p key={`${warning.code}-${index}`}>{translateAnalysisNotice(warning, t)}</p>
          ))}
          {!record.analysis.chartVerified && <p>{t('test.capture.colourReadInvalid')}</p>}
          {record.analysis.readWindowS && <p>{t('test.capture.readWindow', { reagent: record.analysis.reagent, seconds: record.analysis.readWindowS })}</p>}
        </div>
      )}

      <p className="mt-4 rounded-2xl bg-ink-900/50 p-4 text-base font-semibold text-mist-500">
        {t('test.capture.screeningDisclaimer')}
      </p>
    </div>
  )
}

function Row({ label, value, mono }: { label: string; value: string; mono?: boolean }) {
  return (
    <div>
      <dt className="text-mist-700">{label}</dt>
      <dd className={cn('mt-0.5 font-medium text-mist-100', mono && 'font-mono')}>{value}</dd>
    </div>
  )
}
