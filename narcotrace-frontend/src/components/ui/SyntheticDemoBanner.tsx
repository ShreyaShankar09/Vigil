import { useI18n } from '@/lib/i18n'

export function SyntheticDemoBanner() {
  const { t } = useI18n()

  return (
    <div role="note" className="fixed inset-x-0 top-0 z-50 flex min-h-7 items-center justify-center border-b border-caution-500/30 bg-caution-950 px-3 py-1 text-center text-xs font-semibold tracking-wide text-caution-200">
      {t('common.syntheticDemoBanner')}
    </div>
  )
}
