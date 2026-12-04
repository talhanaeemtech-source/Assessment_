const milesFormatter = new Intl.NumberFormat('en-US', { maximumFractionDigits: 1 })
const wholeFormatter = new Intl.NumberFormat('en-US', { maximumFractionDigits: 0 })

export function formatMiles(miles: number): string {
  return `${milesFormatter.format(miles)} mi`
}

export function formatWholeMiles(miles: number): string {
  return `${wholeFormatter.format(miles)} mi`
}

export function formatDuration(hours: number): string {
  const totalMinutes = Math.round(hours * 60)
  const h = Math.floor(totalMinutes / 60)
  const m = totalMinutes % 60
  return h === 0 ? `${m} min` : `${h} h ${String(m).padStart(2, '0')} min`
}

export function formatWeight(lb: number): string {
  return `${wholeFormatter.format(lb)} lb`
}

/** Local date-time with the zone abbreviation, e.g. "Sat, Dec 5, 6:00 PM CST". */
export function formatDateTime(iso: string): string {
  return new Intl.DateTimeFormat('en-US', {
    weekday: 'short',
    month: 'short',
    day: 'numeric',
    hour: 'numeric',
    minute: '2-digit',
    timeZoneName: 'short',
  }).format(new Date(iso))
}

/** Weather values: `null` means the provider sent no data, shown as such (never as 0). */
export function formatMph(mph: number | null): string {
  return mph === null ? 'No data' : `${Math.round(mph)} mph`
}

export function formatRate(inPerHr: number | null): string {
  return inPerHr === null ? 'No data' : `${inPerHr.toFixed(2)} in/h`
}

export function formatTemperature(f: number | null): string {
  return f === null ? 'No data' : `${Math.round(f)} °F`
}

/** Short local time for compact tables, e.g. "Sat 6:00 PM". */
export function formatShortDateTime(iso: string): string {
  return new Intl.DateTimeFormat('en-US', { weekday: 'short', hour: 'numeric', minute: '2-digit' }).format(
    new Date(iso),
  )
}
