/** Plan times are wall-clock times in the city. They are read as UTC and printed as UTC, so the
 *  traveller's own timezone never shifts them. */
const asUtc = (iso: string) => new Date(`${iso.length === 10 ? `${iso}T00:00:00` : iso}Z`)
const fmt = (o: Intl.DateTimeFormatOptions) => new Intl.DateTimeFormat('en-IN', { timeZone: 'UTC', ...o })

const rupees = new Intl.NumberFormat('en-IN', { style: 'currency', currency: 'INR', maximumFractionDigits: 0 })
const day = fmt({ weekday: 'short', day: 'numeric', month: 'short' })
const longDay = fmt({ weekday: 'long', day: 'numeric', month: 'long' })
const time = fmt({ hour: 'numeric', minute: '2-digit', hour12: true })

export const money = (n: number) => rupees.format(Math.round(n) || 0)
export const formatDay = (iso: string) => day.format(asUtc(iso))
export const formatLongDay = (iso: string) => longDay.format(asUtc(iso))
export const formatTime = (iso: string) => time.format(asUtc(iso)).replace(/\s/g, '\u00a0')
export const addDays = (isoDate: string, n: number) => {
  const d = asUtc(isoDate)
  d.setUTCDate(d.getUTCDate() + n)
  return d.toISOString().slice(0, 10)
}
export const daysBetween = (a: string, b: string) => Math.round((+asUtc(b) - +asUtc(a)) / 86_400_000)
export const duration = (min: number) => {
  const [h, m] = [Math.floor(min / 60), min % 60]
  return [h && `${h} hr`, (m || !h) && `${m} min`].filter(Boolean).join(' ')
}
/** "2027-01" plus 2 is "2027-03". */
export const addMonths = (month: string, n: number) => {
  const d = new Date(`${month}-01T00:00:00Z`)
  d.setUTCMonth(d.getUTCMonth() + n)
  return d.toISOString().slice(0, 7)
}
const month = fmt({ month: 'long', year: 'numeric' })
export const formatMonth = (iso: string) => month.format(asUtc(iso))
/** "16:30" as 4:30 pm. */
export const clock = (hhmm: string) => (hhmm === '24:00' ? 'midnight' : formatTime(`2000-01-01T${hhmm}:00`))
