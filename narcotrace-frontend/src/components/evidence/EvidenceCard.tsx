import { Link } from 'react-router-dom'
import { MapPin, ChevronRight } from 'lucide-react'
import type { EvidenceRecord } from '@/types'
import { VerdictBadge, SyncBadge } from '@/components/ui/StatusBadge'
import { formatTime } from '@/lib/utils'
import { useI18n } from '@/lib/i18n'

export function EvidenceCard({ record }: { record: EvidenceRecord }) {
  const { t } = useI18n()
  return (
    <Link
      to={`/evidence/${record.id}`}
      className="flex min-h-24 items-center justify-between gap-3 rounded-2xl border border-line-800 bg-ink-700/50 p-5 shadow-card transition-all duration-180 hover:-translate-y-0.5 hover:border-line-600 hover:bg-ink-700"
    >
      <div className="min-w-0 flex-1">
        <div className="flex items-center gap-2">
          <p className="font-mono text-sm font-medium text-mist-100">{record.id}</p>
          {record.verdict ? <VerdictBadge verdict={record.verdict} /> : <span className="text-sm text-caution-400">{t('evidence.notYetAnalysed')}</span>}
        </div>
        <p className="mt-1 truncate text-sm text-mist-300">{record.substance ?? t('evidence.notYetAnalysed')}</p>
        <div className="mt-2 flex items-center gap-3 text-sm text-mist-700">
          <span className="tabular">{formatTime(record.timestamp)}</span>
          <span className="flex items-center gap-1">
            <MapPin className="h-3 w-3" />
            {record.location || t('evidence.locationUnavailable')}
          </span>
        </div>
      </div>
      <div className="flex shrink-0 flex-col items-end gap-2">
        <SyncBadge status={record.syncStatus} />
        <ChevronRight className="h-6 w-6 text-mist-700" />
      </div>
    </Link>
  )
}

