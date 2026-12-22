import { useI18n } from 'vue-i18n'

import type { Education, Experience } from '@/api/types'
import type { TimelineEntry } from '@/components/TimelineList.vue'
import { formatPeriod } from '@/utils/dates'

import { useLocale } from './useLocale'

/** Shared mapping from experience/education to timeline entries, so every page shows dates alike. */
export function useTimelines() {
  const { t } = useI18n()
  const { locale } = useLocale()
  const period = (start: string, end: string | null) =>
    formatPeriod(start, end, locale.value, t('date.present'))

  const experiences = (items: Experience[], text: 'summary' | 'description'): TimelineEntry[] =>
    items.map((item, index) => ({
      key: `${item.company}-${item.start_date}-${index}`,
      title: item.title,
      subtitle: item.company,
      period: period(item.start_date, item.end_date),
      text: item[text],
    }))

  const education = (items: Education[]): TimelineEntry[] =>
    items.map((item, index) => ({
      key: `${item.institution}-${item.start_date}-${index}`,
      title: item.title,
      subtitle: item.institution,
      period: period(item.start_date, item.end_date),
      text: item.description,
    }))

  return { experiences, education }
}
