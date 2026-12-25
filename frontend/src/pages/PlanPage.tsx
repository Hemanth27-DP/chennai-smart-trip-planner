import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { Link, useParams } from 'react-router'
import { api, type Direction, type Item, type Place, type Plan } from '../api/client'
import { Costs } from '../components/Costs'
import { GuideDialog } from '../components/GuideDialog'
import { SwapDialog, TransportDialog } from '../components/EditDialogs'
import { ErrorState, Est, FormError, Loading, Sample } from '../components/ui'
import { copy } from '../copy'
import { addDays, formatLongDay, formatTime, money } from '../format'

type Open = { kind: 'guide'; place: Place } | { kind: 'swap'; item: Item } | { kind: 'transport'; direction: Direction } | null

export function PlanPage() {
  const id = Number(useParams().id)
  const qc = useQueryClient()
  const [open, setOpen] = useState<Open>(null)
  const [said, setSaid] = useState('')
  const plan = useQuery({ queryKey: ['plan', id], queryFn: () => api.plan(id) })
  const update = (p: Plan) => {
    qc.setQueryData(['plan', id], p)
    void qc.invalidateQueries({ queryKey: ['trip', p.trip_id] })
    void qc.invalidateQueries({ queryKey: ['alternatives', id], refetchType: 'none' })
    void qc.invalidateQueries({ queryKey: ['transport', id], refetchType: 'none' })
    setSaid(copy.plan.totalNow(money(p.total_cost)))
    setOpen(null)
  }
  const rest = useMutation({ mutationFn: (item: number) => api.rest(id, item), onSuccess: update })

  if (plan.error) return <div className="page"><ErrorState error={plan.error} retry={() => void plan.refetch()} /></div>
  if (!plan.data) return <div className="page"><Loading rows={5} /></div>
  const p = plan.data
  const draft = p.trip_status === 'draft'
  const days = [...new Set(p.items.map((i) => i.day))].sort((a, b) => a - b)
  const firstDay = p.outbound.arrives.slice(0, 10)
  const action = draft ? (
    <Link className="btn-primary w-full" to={`/plans/${id}/confirm`}>{copy.plan.confirm}</Link>
  ) : (
    <Link className="btn-primary w-full" to={`/trips/${p.trip_id}/booking`}>{copy.plan.viewBooking}</Link>
  )
  return (
    <div className="page pb-28 lg:pb-12">
      <Link className="btn-text" to={`/trips/${p.trip_id}`}>{copy.plan.back}</Link>
      <h1 className="mt-1">{copy.plan.title(copy.mode(p.transport_mode))}</h1>
      <p role="status" className="sr-only">{said}</p>
      <div className="mt-8 grid items-start gap-10 lg:grid-cols-[1fr_21rem]">
        <aside className="panel p-5 lg:sticky lg:top-6 lg:order-2" aria-labelledby="costs">
          <h2 id="costs" className="text-2xl!">{copy.plan.costs}</h2>
          <div className="mt-2"><Costs plan={p} budget={p.budget} detailed /></div>
          <div className="mt-5 hidden lg:block">{action}</div>
        </aside>
        <div>
          <FormError error={rest.error} />
          {days.map((d) => (
            <Day key={d} day={d} date={d === 0 ? p.outbound.departs : addDays(firstDay, d - 1)} items={p.items.filter((i) => i.day === d)}
              draft={draft} busy={rest.isPending} outboundStart={p.outbound.departs} open={setOpen} rest={(i) => rest.mutate(i.id)} />
          ))}
          <p className="mt-6 text-muted">{copy.plan.unverified}</p>
        </div>
      </div>
      <div className="fixed inset-x-0 bottom-0 z-10 border-t border-line bg-white px-4 py-3 lg:hidden">
        <div className="mx-auto flex max-w-6xl items-center gap-4">
          <p className="shrink-0 leading-tight">
            <span className="block text-sm text-muted">{copy.plan.total}</span>
            <span className={`text-xl font-bold tabular-nums ${p.within_budget ? '' : 'text-clay-dark'}`}>{money(p.total_cost)}</span>
          </p>
          <div className="ml-auto w-full max-w-60">{action}</div>
        </div>
      </div>
      {open?.kind === 'guide' && <GuideDialog place={open.place} onClose={() => setOpen(null)} />}
      {open?.kind === 'swap' && <SwapDialog plan={p} item={open.item} onDone={update} onClose={() => setOpen(null)} />}
      {open?.kind === 'transport' && <TransportDialog plan={p} direction={open.direction} onDone={update} onClose={() => setOpen(null)} />}
    </div>
  )
}

function Day({ day, date, items, draft, busy, outboundStart, open, rest }: {
  day: number; date: string; items: Item[]; draft: boolean; busy: boolean; outboundStart: string; open: (o: Open) => void; rest: (i: Item) => void
}) {
  return (
    <section className="mb-10" aria-labelledby={`day-${day}`}>
      <h2 id={`day-${day}`}>
        {day === 0 ? copy.plan.travelDay : copy.plan.day(day)}
        <span className="ml-3 font-sans text-lg text-muted">{formatLongDay(date)}</span>
      </h2>
      <ol className="mt-4">
        {items.map((i) => (
          <Stop key={i.id} item={i} draft={draft} busy={busy} outboundStart={outboundStart} open={open} rest={rest} />
        ))}
      </ol>
      {day > 0 && !items.some((i) => i.type === 'poi') && <p className="mt-2 text-muted">{copy.plan.empty}</p>}
    </section>
  )
}

const DOT: Record<Item['type'], string> = {
  poi: 'bg-clay border-clay',
  hotel: 'bg-bay-700 border-bay-700',
  intercity: 'bg-bay-900 border-bay-900',
  rest: 'bg-white border-saffron',
  transfer: 'hidden',
}

function Stop({ item: i, draft, busy, outboundStart, open, rest }: {
  item: Item; draft: boolean; busy: boolean; outboundStart: string; open: (o: Open) => void; rest: (i: Item) => void
}) {
  const c = copy.plan
  const small = i.type === 'transfer'
  return (
    <li data-type={i.type} className="grid grid-cols-[5.25rem_1fr] sm:grid-cols-[5.5rem_1fr]">
      <time dateTime={i.start} className={`pt-0.5 tabular-nums ${small ? 'text-base text-muted' : 'font-semibold'}`}>{formatTime(i.start)}</time>
      <div className={`relative border-l-2 pb-5 pl-6 ${small ? 'border-dashed border-line' : 'border-line'}`}>
        <span aria-hidden="true" className={`absolute top-2 -left-[7px] size-3 rounded-full border-2 ${DOT[i.type]}`} />
        {small ? (
          <p className="text-base text-muted">
            {i.label}. {i.detail}. <span className="whitespace-nowrap">{money(i.cost)} <Est /></span>
          </p>
        ) : (
          <>
            <div className="flex flex-wrap items-baseline justify-between gap-x-4">
              <h3>{i.label}</h3>
              {i.cost > 0 && <span className="tabular-nums">{money(i.cost)}</span>}
            </div>
            <p className="text-muted">
              {i.type !== 'intercity' && `${formatTime(i.start)} – ${formatTime(i.end)}`}
              {i.detail && (i.type === 'intercity' ? i.detail : `. ${i.detail}`)}
              {(i.type === 'hotel' || i.type === 'intercity') && <> <Sample /></>}
            </p>
            <div className="flex flex-wrap gap-x-5">
              {i.type === 'poi' && i.poi && (
                <button type="button" className="btn-text" aria-label={c.actionFor(c.guide, i.label)} onClick={() => open({ kind: 'guide', place: i.poi! })}>{c.guide}</button>
              )}
              {draft && i.type === 'poi' && (
                <>
                  <button type="button" className="btn-text" aria-label={c.actionFor(c.swap, i.label)} onClick={() => open({ kind: 'swap', item: i })}>{c.swap}</button>
                  <button type="button" className="btn-text" aria-label={c.actionFor(c.rest, i.label)} disabled={busy} onClick={() => rest(i)}>{c.rest}</button>
                </>
              )}
              {draft && i.type === 'rest' && !i.is_lunch && (
                <button type="button" className="btn-text" onClick={() => open({ kind: 'swap', item: i })}>{c.fill}</button>
              )}
              {draft && i.type === 'intercity' && (
                <button type="button" className="btn-text" aria-label={c.actionFor(c.changeTransport, i.label)}
                  onClick={() => open({ kind: 'transport', direction: i.start === outboundStart ? 'outbound' : 'return' })}>{c.changeTransport}</button>
              )}
            </div>
          </>
        )}
      </div>
    </li>
  )
}
