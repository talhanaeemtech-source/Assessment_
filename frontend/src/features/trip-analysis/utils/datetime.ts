const pad = (n: number) => String(n).padStart(2, '0')

/** Value for <input type="datetime-local"> in the browser's local time zone. */
export function toLocalInputValue(date: Date): string {
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}T${pad(
    date.getHours(),
  )}:${pad(date.getMinutes())}`
}

/** The next full hour from `now`, as a datetime-local value (form default). */
export function nextFullHourLocal(now: Date = new Date()): string {
  const next = new Date(now)
  next.setMinutes(0, 0, 0)
  next.setHours(next.getHours() + 1)
  return toLocalInputValue(next)
}

/**
 * Convert a datetime-local value (no zone) to ISO-8601 with the browser's explicit UTC
 * offset. The backend rejects naive times, so the zone is always stated, never assumed.
 */
export function localInputToIsoWithOffset(value: string): string {
  const date = new Date(value)
  const offsetMinutes = -date.getTimezoneOffset()
  const sign = offsetMinutes >= 0 ? '+' : '-'
  const abs = Math.abs(offsetMinutes)
  return `${toLocalInputValue(date)}:00${sign}${pad(Math.floor(abs / 60))}:${pad(abs % 60)}`
}

export function browserTimeZone(): string {
  return Intl.DateTimeFormat().resolvedOptions().timeZone
}
