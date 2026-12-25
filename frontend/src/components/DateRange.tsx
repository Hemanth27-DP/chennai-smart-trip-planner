import { type KeyboardEvent, useEffect, useRef, useState } from 'react'
import { copy } from '../copy'
import { addDays, addMonths, daysBetween, formatDay, formatLongDay, formatMonth } from '../format'
import { Icon } from './Icon'
import { Dialog } from './ui'

const c = copy.journey
const WEEK = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun']

export type Range = { start: string; end: string }

/** One button for both dates. It opens a calendar where the first choice is the start and the second is the end. */
export function DateRange({ value, today, maxDays, onChange, roomy, className = '' }: {
  value: Range; today: string; maxDays: number; onChange: (r: Range) => void; roomy?: boolean; className?: string
}) {
  const [open, setOpen] = useState(false)
  const nights = copy.form.nights(daysBetween(value.start, value.end))
  return (
    <div className={className}>
      <span aria-hidden="true" className="mb-1 block font-semibold">{c.dates}</span>
      <button type="button" className="input flex items-center gap-3 text-left" aria-haspopup="dialog" onClick={() => setOpen(true)}
        aria-label={`${c.dates}: ${c.go} ${formatDay(value.start)}, ${c.back} ${formatDay(value.end)}, ${nights}`}>
        <Icon name="calendar" className="size-5 text-clay" />
        {roomy ? (
          <span className="grid grow grid-cols-2 gap-4 py-1 leading-snug">
            {[[c.go, value.start], [c.back, value.end]].map(([label, day]) => (
              <span key={label}><span className="block text-base text-muted">{label}</span><span className="font-semibold">{formatDay(day)}</span></span>
            ))}
          </span>
        ) : <span className="grow leading-tight font-semibold">{formatDay(value.start)} – {formatDay(value.end)}</span>}
        <span className="text-base whitespace-nowrap text-muted">{nights}</span>
      </button>
      {open && <Calendar value={value} today={today} maxDays={maxDays} onClose={() => setOpen(false)} onChange={onChange} />}
    </div>
  )
}

function Calendar({ value, today, maxDays, onChange, onClose }: {
  value: Range; today: string; maxDays: number; onChange: (r: Range) => void; onClose: () => void
}) {
  const [start, setStart] = useState(value.start)
  const [end, setEnd] = useState<string | null>(value.end)
  const [focus, setFocus] = useState(value.start)
  const [month, setMonth] = useState(value.start.slice(0, 7))
  const grid = useRef<HTMLDivElement>(null)
  const move = useRef(true) // whether the focus should follow the day
  const picking = end === null
  const last = picking ? addDays(start, maxDays - 1) : addMonths(today.slice(0, 7), 12) + '-01'
  const off = (d: string) => d < today || d > last

  useEffect(() => {
    if (!move.current) return
    const go = () => {
      move.current = false
      grid.current?.querySelector<HTMLElement>(`[data-day="${focus}"]`)?.focus()
    }
    if (grid.current?.contains(document.activeElement)) return go()
    // Just opened: the dialog takes the focus first.
    const frame = requestAnimationFrame(go)
    return () => cancelAnimationFrame(frame)
  }, [focus, month])

  const pick = (d: string) => {
    if (!picking || d < start) {
      setStart(d)
      setEnd(null)
    } else setEnd(d)
    setFocus(d)
  }
  const onKey = (e: KeyboardEvent) => {
    const weekday = (new Date(`${focus}T00:00:00Z`).getUTCDay() + 6) % 7
    const step = { ArrowRight: 1, ArrowLeft: -1, ArrowDown: 7, ArrowUp: -7, Home: -weekday, End: 6 - weekday }[e.key]
    if (step === undefined) return
    e.preventDefault()
    const to = addDays(focus, step)
    if (off(to)) return
    move.current = true
    setFocus(to)
    if (to.slice(0, 7) < month) setMonth(to.slice(0, 7))
    else if (to.slice(0, 7) > addMonths(month, matchMedia('(min-width: 40rem)').matches ? 1 : 0)) setMonth(to.slice(0, 7))
  }
  const turn = (n: number) => {
    const next = addMonths(month, n)
    setMonth(next)
    // Keep one day in the grid reachable with the Tab key.
    const first = `${next}-01`
    setFocus(first < today ? today : off(first) ? focus : first)
  }
  const done = () => {
    onChange({ start, end: end ?? start })
    onClose()
  }
  return (
    <Dialog wide title={c.pickTitle} onClose={onClose}>
      <p role="status" className="text-muted">{picking ? c.pickEnd(maxDays) : end === value.end && start === value.start ? c.pickStart : c.picked}</p>
      <div className="mt-4 grid grid-cols-2 gap-3">
        {([[c.go, start, !picking], [c.back, end, picking]] as const).map(([label, day, on]) => (
          <p key={label} className={`rounded-xl border-2 bg-white px-4 py-2 ${on ? 'border-bay-700' : 'border-line'}`}>
            <span className="block text-base text-muted">{label}</span>
            <span className="font-bold">{day ? formatDay(day) : '–'}</span>
          </p>
        ))}
      </div>
      <div className="mt-4 flex justify-between">
        <button type="button" className="btn-text disabled:invisible" disabled={month <= today.slice(0, 7)} onClick={() => turn(-1)}>{c.previous}</button>
        <button type="button" className="btn-text disabled:invisible" disabled={`${addMonths(month, 1)}-01` > last} onClick={() => turn(1)}>{c.next}</button>
      </div>
      <div ref={grid} onKeyDown={onKey} className="grid items-start gap-x-8 sm:grid-cols-2">
        {[month, addMonths(month, 1)].map((m, i) => (
          <Month key={m} month={m} className={i ? 'max-sm:hidden' : ''} off={off} start={start} end={end} focus={focus} pick={pick} />
        ))}
      </div>
      <div className="mt-5 flex flex-wrap items-center justify-between gap-3">
        <p className="font-semibold">{end && copy.form.nights(daysBetween(start, end))}</p>
        <button type="button" className="btn-primary" disabled={picking} onClick={done}>{c.use}</button>
      </div>
    </Dialog>
  )
}

function Month({ month, off, start, end, focus, pick, className }: {
  month: string; off: (d: string) => boolean; start: string; end: string | null; focus: string; pick: (d: string) => void; className: string
}) {
  const first = `${month}-01`
  const blanks = (new Date(`${first}T00:00:00Z`).getUTCDay() + 6) % 7
  const count = daysBetween(first, `${addMonths(month, 1)}-01`)
  const cells = [...Array<null>(blanks).fill(null), ...Array.from({ length: count }, (_, i) => addDays(first, i))]
  const weeks = Array.from({ length: Math.ceil(cells.length / 7) }, (_, i) => cells.slice(i * 7, i * 7 + 7))
  return (
    <table className={`w-full table-fixed border-collapse text-center ${className}`}>
      <caption className="pb-2 text-lg font-bold">{formatMonth(first)}</caption>
      <thead><tr>{WEEK.map((d) => <th key={d} scope="col" className="pb-1 text-sm font-semibold text-muted">{d}</th>)}</tr></thead>
      <tbody>
        {weeks.map((week, w) => (
          <tr key={w}>
            {Array.from({ length: 7 }, (_, i) => {
              const d = week[i]
              if (!d) return <td key={i} />
              const edge = d === start || d === end
              const inside = end !== null && d > start && d < end
              const role = [d === start && c.startDay, d === end && c.endDay].filter(Boolean).join(', ')
              return (
                <td key={i} className="p-0.5">
                  <button type="button" data-day={d} disabled={off(d)} tabIndex={d === focus ? 0 : -1} aria-pressed={edge || inside}
                    aria-label={`${formatLongDay(d)}${role && `, ${role}`}`} onClick={() => pick(d)}
                    className={`h-11 w-full rounded-lg font-semibold tabular-nums disabled:font-normal disabled:text-[#767f7c] ${edge ? 'bg-bay-700 text-white' : inside ? 'bg-bay-100' : 'enabled:hover:bg-bay-100'}`}>
                    {Number(d.slice(8))}
                  </button>
                </td>
              )
            })}
          </tr>
        ))}
      </tbody>
    </table>
  )
}
