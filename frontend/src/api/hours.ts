/**
 * The opening hours, as the customer sees them.
 *
 * The stall page shows **today's** hours only; the arrow beside them opens the
 * week, where days with the same hours are merged: "Mon–Fri 11:00–14:00".
 */

export interface OpeningHour {
  weekday: number
  open_time: string
  close_time: string
  is_closed: boolean
}

const WEEKDAYS_EN = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun']
const WEEKDAYS_ZH = ['一', '二', '三', '四', '五', '六', '日']

function weekdays(lang: 'en' | 'zh_TW'): string[] {
  return lang === 'zh_TW' ? WEEKDAYS_ZH : WEEKDAYS_EN
}

/** Today's hours, as one line: "11:00–14:00". */
export function todayHours(hours: OpeningHour[], _lang: 'en' | 'zh_TW'): string {
  const today = new Date().getDay() - 1 // Monday is 0
  const todayRows = hours.filter((entry) => entry.weekday === today && !entry.is_closed)
  if (!todayRows.length) return ''
  return todayRows.map((entry) => `${entry.open_time}–${entry.close_time}`).join(', ')
}

/** The week, with the days that share hours merged. */
export function mergedWeek(hours: OpeningHour[], lang: 'en' | 'zh_TW'): string[] {
  const names = weekdays(lang)

  // Group the days by their hours.
  const groups = new Map<string, number[]>()
  for (const entry of hours) {
    if (entry.is_closed) continue
    const key = `${entry.open_time}–${entry.close_time}`
    if (!groups.has(key)) groups.set(key, [])
    groups.get(key)!.push(entry.weekday)
  }

  const lines: string[] = []
  for (const [times, days] of groups) {
    days.sort((a, b) => a - b)
    // Merge runs of consecutive days.
    const runs: number[][] = []
    for (const day of days) {
      const last = runs[runs.length - 1]
      if (last && last[last.length - 1] === day - 1) last.push(day)
      else runs.push([day])
    }
    for (const run of runs) {
      const first = names[run[0]]
      const last = names[run[run.length - 1]]
      const span = run.length > 1 ? `${first}–${last}` : first
      lines.push(`${span} ${times}`)
    }
  }
  return lines
}

/** The time of a slot, as "11:00". */
export function slotTime(iso: string, lang: 'en' | 'zh_TW'): string {
  return new Date(iso).toLocaleTimeString(lang === 'zh_TW' ? 'zh-TW' : 'en-GB', {
    hour: '2-digit',
    minute: '2-digit',
  })
}
