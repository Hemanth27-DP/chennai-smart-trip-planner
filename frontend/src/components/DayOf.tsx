import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { api, type Plan, type Replan, type ReplanIn, type Today } from '../api/client'
import { copy } from '../copy'
import { addDays, daysBetween, duration, formatDay, formatTime, money } from '../format'
import { Dialog, ErrorState, Field, FormError, Loading, Notice, Tag } from './ui'

const c = copy.live
const LATE = [15, 30, 60, 90, 120]

/** During the trip: what is on now, and the rest of the day again after a delay. Before it: the same, as practice. */
export function DayOf({ plan }: { plan: Plan }) {
  const now = useQuery({ queryKey: ['today', plan.id], queryFn: () => api.today(plan.id), refetchInterval: 60_000 })
  const t = now.data
  if (!t || t.phase === 'after') return null
  const log = plan.changes.length > 0 && (
    <div className="mt-5 border-t border-line pt-4">
      <h3>{c.changes}</h3>
      <ul className="mt-1 list-disc pl-5 marker:text-clay">{plan.changes.map((x) => <li key={x.at + x.text}>{formatDay(x.at)}, {formatTime(x.at)}. {x.text}</li>)}</ul>
    </div>
  )
  if (t.practice)
    return (
      <details className="panel mb-10 p-5 sm:p-6">
        <summary className="cursor-pointer font-display text-2xl text-bay-900">{c.practiceTitle}</summary>
        <p className="mt-2 max-w-2xl text-muted">{c.practiceLead}</p>
        <Practice plan={plan} first={t.first} last={t.last} />
        {log}
      </details>
    )
  return (
    <section className="panel mb-10 p-5 sm:p-6" aria-labelledby="today">
      <h2 id="today">{c.title}</h2>
      <p className="mt-1 text-muted">{c.lead}</p>
      <Controls plan={plan} today={t} />
      {log}
    </section>
  )
}

function Practice({ plan, first, last }: { plan: Plan; first: string; last: string }) {
  // Start in the middle of the fullest day, where a delay has something to change
  const stops = plan.items.filter((i) => i.type === 'poi')
  const on = (day: number) => stops.filter((i) => i.day === day)
  const full = [...new Set(stops.map((i) => i.day))].map(on).sort((a, b) => b.length - a.length)[0]
  const start = full?.[0].end ?? first
  const [date, setDate] = useState(start.slice(0, 10))
  const [time, setTime] = useState(start.slice(11, 16))
  const typed = `${date}T${time || '12:00'}:00`
  const at = typed < first ? first : typed > last ? last : typed // before arrival or after leaving there is nothing to replan
  const today = useQuery({ queryKey: ['today', plan.id, at], queryFn: () => api.today(plan.id, at), placeholderData: (old) => old })
  const days = Array.from({ length: daysBetween(first.slice(0, 10), last.slice(0, 10)) + 1 }, (_, n) => addDays(first.slice(0, 10), n))
  return (
    <>
      <div className="mt-4 flex flex-wrap gap-4">
        <Field label={c.day}>
          {(p) => <select {...p} className="input" value={date} onChange={(e) => setDate(e.target.value)}>{days.map((d, n) => <option key={d} value={d}>{copy.plan.day(n + 1)}, {formatDay(d)}</option>)}</select>}
        </Field>
        <Field label={c.time}>{(p) => <input {...p} type="time" className="input" value={time} onChange={(e) => setTime(e.target.value)} />}</Field>
      </div>
      {today.error ? <ErrorState error={today.error} retry={() => void today.refetch()} /> : today.data ? <Controls plan={plan} today={today.data} at={at} /> : <Loading rows={1} />}
    </>
  )
}

function Controls({ plan, today: t, at }: { plan: Plan; today: Today; at?: string }) {
  const [late, setLate] = useState(30)
  const [asked, setAsked] = useState<{ body: ReplanIn; skipped?: string } | null>(null)
  const preview = useMutation({ mutationFn: (body: ReplanIn) => api.replan(plan.id, body) })
  const ask = (body: ReplanIn, skipped?: string) => {
    setAsked({ body, skipped })
    preview.mutate(body)
  }
  return (
    <>
      <dl className="mt-4 grid gap-3 sm:grid-cols-2">
        <div className="rounded-xl bg-bay-100 px-4 py-3"><dt className="text-base text-muted">{c.now}, {formatTime(t.now)}</dt><dd className="font-semibold">{t.here ?? c.nowNothing}</dd></div>
        <div className="rounded-xl bg-saffron-100 px-4 py-3"><dt className="text-base text-muted">{c.next}{t.next && `, ${formatTime(t.next.start)}`}</dt><dd className="font-semibold">{t.next?.label ?? c.nextNothing}</dd></div>
      </dl>
      <fieldset className="mt-5">
        <legend className="mb-2 font-semibold">{c.late}</legend>
        <div className="flex flex-wrap gap-2">
          {LATE.map((m) => (
            <label key={m} className="chip has-checked:border-bay-900 has-checked:bg-bay-900 has-checked:text-white has-focus-visible:outline-3 has-focus-visible:outline-offset-2 has-focus-visible:outline-saffron">
              <input type="radio" name="late" className="sr-only" checked={late === m} onChange={() => setLate(m)} /> {duration(m)}
            </label>
          ))}
        </div>
      </fieldset>
      <button type="button" className="btn-primary mt-3 max-sm:w-full" onClick={() => ask({ kind: 'late', minutes: late, at, save: false })}>{c.lateGo}</button>
      {t.ahead.length > 0 && (
        <div className="mt-5">
          <h3>{c.skip}</h3>
          <ul className="mt-2 divide-y divide-line">
            {t.ahead.map((i) => (
              <li key={i.id} className="flex flex-wrap items-center justify-between gap-x-4 gap-y-1 py-2">
                <span><span className="text-muted tabular-nums">{formatTime(i.start)}</span> {i.label}</span>
                <button type="button" className="btn-quiet px-4! py-1! text-base" aria-label={copy.plan.actionFor(c.skipThis, i.label)}
                  onClick={() => ask({ kind: 'skip', item_id: i.id, minutes: 30, at, save: false }, i.label)}>{c.skipThis}</button>
              </li>
            ))}
          </ul>
        </div>
      )}
      {asked && (
        <Dialog title={c.previewTitle} onClose={() => setAsked(null)}>
          {preview.error ? <ErrorState error={preview.error} retry={() => preview.mutate(asked.body)} />
            : preview.data ? <Preview plan={plan} asked={asked.body} skipped={asked.skipped} r={preview.data} close={() => setAsked(null)} />
              : <Loading label={c.working} />}
        </Dialog>
      )}
    </>
  )
}

function Preview({ plan, asked, skipped, r, close }: { plan: Plan; asked: ReplanIn; skipped?: string; r: Replan; close: () => void }) {
  const qc = useQueryClient()
  const save = useMutation({
    mutationFn: () => api.replan(plan.id, { ...asked, at: r.now, save: true }),
    onSuccess: async () => {
      await Promise.all([['plan', plan.id], ['today', plan.id], ['trip', plan.trip_id]].map((queryKey) => qc.invalidateQueries({ queryKey })))
      close()
    },
  })
  const cost = Math.round(r.cost_change)
  return (
    <div className="space-y-4">
      <div role="status" className="space-y-1">
        {r.unchanged && !r.warning && <p className="font-semibold">{c.unchanged}</p>}
        {skipped && <p>{c.skipped(skipped)}</p>}
        {r.moved.map((m) => <p key={m.label}>{c.moved(m.label, formatTime(m.was), formatTime(m.now))}</p>)}
        {r.dropped.length > 0 && <p>{c.dropped(r.dropped.join(', '))}</p>}
        {r.added.length > 0 && <p>{c.added(r.added.join(', '))}</p>}
        {!r.unchanged && <p className="font-semibold">{!cost ? copy.plan.noCostChange : cost > 0 ? copy.plan.more(money(cost)) : copy.plan.less(money(-cost))}</p>}
      </div>
      {r.warning && <Notice tone="clay" role="alert">{r.warning}</Notice>}
      <ol className="divide-y divide-line rounded-xl border border-line bg-white px-4">
        {r.items.map((i) => (
          <li key={i.start + i.label} className={`flex gap-3 py-2 ${i.state === 'past' ? 'text-muted' : ''}`}>
            <span className="w-20 shrink-0 tabular-nums">{formatTime(i.start)}</span>
            <span className={`grow ${i.type === 'poi' ? 'font-semibold' : 'text-base text-muted'}`}>{i.label}</span>
            {i.type === 'poi' && c.states[i.state] && <span><Tag tone={i.state === 'past' ? 'sand' : i.state === 'new' ? 'bay' : 'saffron'}>{c.states[i.state]}</Tag></span>}
          </li>
        ))}
      </ol>
      <FormError error={save.error} />
      {r.practice ? <p className="text-base text-muted">{c.practiceNote}</p> : !r.unchanged && (
        <div className="flex flex-wrap gap-3">
          <button type="button" className="btn-primary" disabled={save.isPending} onClick={() => save.mutate()}>{save.isPending ? c.saving : c.use}</button>
          <button type="button" className="btn-quiet" onClick={close}>{c.keep}</button>
        </div>
      )}
    </div>
  )
}
