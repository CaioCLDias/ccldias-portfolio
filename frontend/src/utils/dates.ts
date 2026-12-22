import type { IsoDate, Locale } from '@/api/types'

import { htmlLang } from '@/i18n/locale'

/** API dates are calendar dates ("2023-12-01"); formatting in UTC keeps them from shifting a day. */
export function formatMonthYear(date: IsoDate, locale: Locale): string {
  return new Intl.DateTimeFormat(htmlLang(locale), {
    month: 'short',
    year: 'numeric',
    timeZone: 'UTC',
  }).format(new Date(`${date}T00:00:00Z`))
}

export function formatPeriod(
  start: IsoDate,
  end: IsoDate | null,
  locale: Locale,
  presentLabel: string,
): string {
  const until = end ? formatMonthYear(end, locale) : presentLabel
  return `${formatMonthYear(start, locale)} – ${until}`
}
