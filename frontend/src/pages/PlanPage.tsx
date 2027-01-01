import { useIsMutating, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { Link, useParams } from 'react-router'
import { api, type Direction, type Item, type Place, type Plan } from '../api/client'
import { BudgetBar, Costs } from '../components/Costs'
import { DayOf } from '../components/DayOf'
import { ClipDialog } from '../components/Clip'
import { GuideDialog } from '../components/GuideDialog'
import { Icon, type IconName } from '../components/Icon'
import { PageHead } from '../components/PageHead'
import { PlacePhoto } from '../components/Photo'
import { AddDialog, HotelDialog, ModeSwitch, SwapDialog, TransportDialog } from '../components/EditDialogs'
import { ErrorState, Est, FormError, Loading, Sample } from '../components/ui'
import { copy } from '../copy'
import { addDays, duration, formatDay, formatLongDay, formatTime, money } from '../format'

type Open = { kind: 'guide'; place: Place } | { kind: 'clip'; place: Place } | { kind: 'hotel' } | { kind: 'add' } | { kind: 'swap'; item: Item } | { kind: 'transport'; direction: Direction } | null

export function PlanPage() {
  const id = Number(useParams().id)
  const qc = useQueryClient()
  const [open, setOpen] = useState<Open>(null)
  const [said, setSaid] = useState<{ text: string; dropped: string } | null>(null)
  const plan = useQuery({ queryKey: ['plan', id], queryFn: () => api.plan(id) })
  const update = (p: Plan, asked: string[] = []) => {
    const old = plan.data!
    const gone = old.places.filter((x) => !p.places.some((y) => y.id === x.id) && !asked.includes(x.name)).map((x) => x.name)
    const diff = Math.round(p.total_cost - old.total_cost)
    const change = !diff ? '' : diff < 0 ? copy.plan.saved(money(-diff)) : copy.plan.more(money(diff))
    setSaid({ text: p.within_budget ? copy.plan.fits(change) : copy.plan.tooMuch(money(-p.remaining), change), dropped: gone.length ? copy.plan.dropped(gone.join(', ')) : '' })
    qc.setQueryData(['plan', id], p)
    void qc.invalidateQueries({ queryKey: ['trip', p.trip_id] })
    void qc.invalidateQueries({ queryKey: ['modes', id] })
    for (const key of ['alternatives', 'transport', 'hotels', 'add']) qc.removeQueries({ queryKey: [key, id] })
    setOpen(null)
  }
  const rest = useMutation({ mutationFn: (item: Item) => api.rest(id, item.id), onSuccess: (p, item) => update(p, [item.label]) })
  const reopen = useMutation({
    mutationFn: (trip: number) => api.reopen(trip),
    onSuccess: (t) => {
      qc.removeQueries({ queryKey: ['booking', t.id] })
      for (const key of [['plan'], ['trip', t.id], ['trips'], ['reminders']]) void qc.invalidateQueries({ queryKey: key })
    },
  })
  const saving = useIsMutating() > 0 // one change at a time: finishing one closes any open window

  if (plan.error) return <div className="page"><ErrorState error={plan.error} retry={() => void plan.refetch()} /></div>
  if (!plan.data) return <div className="page"><Loading rows={5} /></div>
  const p = plan.data
  const draft = p.trip_status === 'draft'
  const days = [...new Set(p.items.map((i) => i.day))].sort((a, b) => a - b)
  const firstDay = p.outbound.arrives.slice(0, 10)
  const dateOf = (d: number) => (d === 0 ? p.outbound.departs : addDays(firstDay, d - 1))
  const action = draft ? (
    <Link className="btn-primary w-full" to={`/plans/${id}/confirm`}>{copy.plan.confirm}</Link>
  ) : (
    <Link className="btn-primary w-full" to={`/trips/${p.trip_id}/booking`}>{copy.plan.viewBooking}</Link>
  )
  return (
    <>
      <PageHead compact title={copy.plan.title(copy.mode(p.transport_mode))}
        before={<Link className="btn-text text-white! decoration-saffron!" to={`/trips/${p.trip_id}`}>{copy.plan.back}</Link>}>
        <p>{formatDay(p.outbound.departs)} – {formatDay(p.inbound.arrives)}. {copy.trip.places(p.places.length)}{p.hotel && `. ${p.hotel.name}, ${p.hotel.area}`}</p>
      </PageHead>
      <nav aria-label={copy.plan.days} className="sticky top-0 z-10 border-b border-line bg-white">
        <ul className="mx-auto flex max-w-6xl gap-2 overflow-x-auto px-4 py-2 sm:px-6">
          {days.map((d) => (
            <li key={d}><a className="chip" href={`#day-${d}`}>{d === 0 ? copy.plan.travelDay : copy.plan.day(d)}
              <span className="font-normal text-muted">{formatDay(dateOf(d))}</span></a></li>
          ))}
        </ul>
      </nav>
      <div className="page pt-6! pb-28! lg:pb-12!">
        <div role="status" className="sticky top-16 z-10">
          {said && (
            <div className="mb-6 flex items-start justify-between gap-4 rounded-xl bg-bay-900 px-4 py-3 text-white shadow-lg">
              <p><strong>{copy.plan.updated}.</strong> {said.text} {said.dropped}</p>
              <button type="button" className="shrink-0 font-semibold underline underline-offset-4" onClick={() => setSaid(null)}>{copy.close}</button>
            </div>
          )}
        </div>
        {p.trip_status === 'confirmed' && (
          <section className="panel mb-10 flex flex-wrap items-center justify-between gap-x-8 gap-y-4 p-5 sm:p-6" aria-labelledby="locked">
            <div className="max-w-2xl">
              <h2 id="locked" className="text-2xl!">{copy.plan.lockedTitle}</h2>
              <p className="mt-1">{copy.plan.lockedLead}</p>
              <p className="text-base text-muted">{copy.plan.lockedTicks}</p>
              <FormError error={reopen.error} />
            </div>
            <button type="button" className="btn-primary max-sm:w-full" disabled={reopen.isPending} onClick={() => reopen.mutate(p.trip_id)}><Icon name="swap" /> {copy.plan.reopen}</button>
          </section>
        )}
        {draft && (
          <section className="panel mb-10 p-5 sm:p-6" aria-labelledby="edit-plan">
            <h2 id="edit-plan">{copy.plan.editTitle}</h2>
            <p className="mt-1 mb-4 text-muted">{copy.plan.editLead}</p>
            <ModeSwitch plan={p} onDone={update} />
            <div className="mt-4 flex flex-wrap gap-3">
              <button type="button" className="btn-quiet" disabled={saving} onClick={() => setOpen({ kind: 'add' })}><Icon name="plus" /> {copy.plan.addPlace}</button>
              {p.hotel && <button type="button" className="btn-quiet" disabled={saving} onClick={() => setOpen({ kind: 'hotel' })}><Icon name="hotel" /> {copy.plan.changeHotel}</button>}
            </div>
          </section>
        )}
        {p.trip_status !== 'completed' && <DayOf plan={p} />}
        <div className="grid items-start gap-10 lg:grid-cols-[1fr_21rem]">
          <div>
            <FormError error={rest.error} />
            {days.map((d) => (
              <Day key={d} day={d} date={dateOf(d)} serviceOf={(i) => (i.start === p.outbound.departs ? p.outbound : p.inbound).name} mode={p.transport_mode} items={p.items.filter((i) => i.day === d)}
                from={p.hotel ? copy.plan.yourHotel : copy.plan.yourStart} draft={draft} busy={saving} outboundStart={p.outbound.departs} open={setOpen} rest={(i) => rest.mutate(i)} />
            ))}
            <Shares plan={p} />
            <Checks plan={p} />
            <p className="mt-6 text-muted">{(p.outbound.source === 'timetable' || p.inbound.source === 'timetable') && copy.plan.timetable}</p>
          </div>
          <aside className="panel p-5 lg:sticky lg:top-20" aria-labelledby="costs">
            <h2 id="costs" className="text-2xl!">{copy.plan.costs}</h2>
            <div className="mt-4"><BudgetBar plan={p} /></div>
            <div className="mt-2"><Costs plan={p} budget={p.budget} detailed /></div>
            <div className="mt-5 hidden lg:block">{action}</div>
          </aside>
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
        {open?.kind === 'swap' && <SwapDialog plan={p} item={open.item} onDone={(n) => update(n, [open.item.label])} onClose={() => setOpen(null)} />}
        {open?.kind === 'clip' && <ClipDialog place={open.place} onClose={() => setOpen(null)} />}
        {open?.kind === 'hotel' && <HotelDialog plan={p} onDone={update} onClose={() => setOpen(null)} />}
        {open?.kind === 'add' && <AddDialog plan={p} onDone={update} onClose={() => setOpen(null)} />}
        {open?.kind === 'transport' && <TransportDialog plan={p} direction={open.direction} onDone={update} onClose={() => setOpen(null)} />}
      </div>
    </>
  )
}

/** The result of the second, independent check of this plan. */
function Checks({ plan }: { plan: Plan }) {
  const c = copy.plan
  return (
    <section className="panel p-5 sm:p-6" aria-labelledby="checks">
      <h2 id="checks">{c.checksTitle}</h2>
      <ul className="mt-4 space-y-3">
        {plan.checks.map((k) => (
          <li key={k.key} className="flex gap-3">
            <span className={`grid size-7 shrink-0 place-items-center rounded-full text-white ${k.ok ? 'bg-bay-700' : 'bg-clay'}`}>
              {k.ok ? <Icon name="check" className="size-4" /> : <span aria-hidden="true" className="font-bold">!</span>}
            </span>
            <span>
              <span className="font-semibold">{c.checks[k.key]}</span> <span className={k.ok ? 'sr-only' : 'font-semibold text-clay-dark'}>{k.ok ? c.checkPassed : c.checkFailed}</span>
              {k.problems.map((x) => <span key={x} className="block text-base text-muted">{x}</span>)}
            </span>
          </li>
        ))}
      </ul>
      <p className="mt-4 text-base text-muted">{c.checksNote} {c.checksFooter}</p>
      <Link className="btn-text" to="/method">{c.checksLink}</Link>
    </section>
  )
}

/** How many of the stops suit each traveller, when they chose separately. */
function Shares({ plan }: { plan: Plan }) {
  if (!plan.travellers.length) return null
  return (
    <section className="panel mb-6 p-5 sm:p-6" aria-labelledby="shares">
      <h2 id="shares">{copy.plan.sharesTitle}</h2>
      <ul className="mt-4 space-y-3">
        {plan.travellers.map((t) => (
          <li key={t.name}>
            <p><strong>{t.name}</strong> {copy.plan.share(t.liked, t.stops)}</p>
            <div aria-hidden="true" className="mt-1 h-2 overflow-hidden rounded-full bg-sand"><div className="h-full bg-bay-700" style={{ width: `${t.stops ? (100 * t.liked) / t.stops : 0}%` }} /></div>
          </li>
        ))}
      </ul>
    </section>
  )
}

const lasts = (i: Item) => (Date.parse(`${i.end}Z`) - Date.parse(`${i.start}Z`)) / 60_000

/** For each place, how far it is from the stop before it. */
function rides(items: Item[], from: string) {
  const out = new Map<number, string>()
  let [last, ride] = [from, 0]
  for (const i of items) {
    if (i.type === 'transfer') ride = lasts(i)
    if (i.type !== 'poi') continue
    if (ride) out.set(i.id, copy.plan.away(duration(ride), last))
    last = i.label
  }
  return out
}

function Day({ day, date, serviceOf, mode, items, from, draft, busy, outboundStart, open, rest }: {
  day: number; date: string; serviceOf: (i: Item) => string; mode: string; items: Item[]; from: string; draft: boolean; busy: boolean; outboundStart: string; open: (o: Open) => void; rest: (i: Item) => void
}) {
  const away = rides(items, from)
  const legs = items.filter((i) => i.type === 'transfer').map(lasts)
  return (
    <section className="mb-10" aria-labelledby={`day-${day}`}>
      <h2 id={`day-${day}`}>
        {day === 0 ? copy.plan.travelDay : copy.plan.day(day)}
        <span className="ml-3 font-sans text-lg text-muted">{formatLongDay(date)}</span>
      </h2>
      {away.size > 0 && <p className="mt-1 text-base text-muted">{copy.plan.dayRides(duration(legs.reduce((a, b) => a + b, 0)), duration(Math.max(...legs)))}</p>}
      <ol className="mt-5">
        {items.map((i) => (
          <Stop key={i.id} item={i} away={away.get(i.id)} service={i.type === 'intercity' ? serviceOf(i) : undefined} mode={mode} draft={draft} busy={busy} outboundStart={outboundStart} open={open} rest={rest} />
        ))}
      </ol>
      {day > 0 && !items.some((i) => i.type === 'poi') && <p className="mt-2 text-muted">{copy.plan.empty}</p>}
    </section>
  )
}

const ICON: Record<Item['type'], IconName | null> = { poi: 'pin', hotel: 'hotel', intercity: null, rest: 'rest', transfer: 'cab' }
const TONE: Record<Item['type'], string> = {
  poi: 'bg-clay text-white',
  hotel: 'bg-bay-700 text-white',
  intercity: 'bg-bay-900 text-white',
  rest: 'bg-saffron-100 text-clay-dark',
  transfer: 'bg-sand text-muted',
}

function Stop({ item: i, away, service, mode, draft, busy, outboundStart, open, rest }: {
  item: Item; away?: string; service?: string; mode: string; draft: boolean; busy: boolean; outboundStart: string; open: (o: Open) => void; rest: (i: Item) => void
}) {
  const c = copy.plan
  const small = i.type === 'transfer'
  const poi = i.type === 'poi' ? i.poi : null
  return (
    <li data-type={i.type} className="relative pb-5 pl-12 not-last:before:absolute not-last:before:inset-y-0 not-last:before:left-[1.0625rem] not-last:before:border-l-2 not-last:before:border-line sm:pl-14">
      <span className={`absolute top-0 left-0 grid size-9 place-items-center rounded-full ${TONE[i.type]}`}>
        <Icon name={ICON[i.type] ?? mode} />
      </span>
      {small ? (
        <p className="pt-1 text-base text-muted">
          <time dateTime={i.start} className="tabular-nums">{formatTime(i.start)}</time>. {i.label}. {i.detail}. <span className="whitespace-nowrap">{money(i.cost)} <Est /></span>
        </p>
      ) : (
        <div className={poi ? 'panel overflow-hidden sm:flex' : 'pt-0.5'}>
          {poi && <PlacePhoto place={poi} className="h-40 w-full sm:h-auto sm:max-h-56 sm:w-48 sm:shrink-0" />}
          <div className={`min-w-0 grow ${poi ? 'px-4 pt-3 pb-1 sm:px-5' : ''}`}>
            <p className="flex justify-between gap-4 font-semibold text-bay-700 tabular-nums">
              <span><time dateTime={i.start}>{formatTime(i.start)}</time>{i.type !== 'intercity' && <> – <time dateTime={i.end}>{formatTime(i.end)}</time></>}</span>
              {i.cost > 0 && <span className="text-ink">{money(i.cost)}</span>}
            </p>
            <h3>{i.label}</h3>
            {away && <p className="flex items-center gap-1.5 text-base font-semibold text-clay-dark"><Icon name="cab" className="size-4" /> {away} <Est /></p>}
            {service && <p className="font-semibold">{service}</p>}
            <p className="text-muted">
              {i.detail}
              {(i.type === 'hotel' || i.type === 'intercity') && <> <Sample /></>}
            </p>
            <div className="flex flex-wrap gap-2 py-2">
              {poi && (
                <button type="button" className="btn-quiet px-4! py-1! text-base" aria-label={c.actionFor(c.guide, i.label)} onClick={() => open({ kind: 'guide', place: poi })}>{c.guide}</button>
              )}
              {poi?.clip && (
                <button type="button" className="btn-quiet px-4! py-1! text-base" aria-label={c.actionFor(copy.clip.watch, i.label)} onClick={() => open({ kind: 'clip', place: poi })}>{copy.clip.watch}</button>
              )}
              {draft && poi && (
                <>
                  <button type="button" className="btn-quiet px-4! py-1! text-base" aria-label={c.actionFor(c.swap, i.label)} disabled={busy} onClick={() => open({ kind: 'swap', item: i })}>{c.swap}</button>
                  <button type="button" className="btn-quiet px-4! py-1! text-base" aria-label={c.actionFor(c.rest, i.label)} disabled={busy} onClick={() => rest(i)}>{c.rest}</button>
                </>
              )}
              {draft && i.type === 'rest' && !i.is_lunch && (
                <button type="button" className="btn-quiet px-4! py-1! text-base" disabled={busy} onClick={() => open({ kind: 'swap', item: i })}>{c.fill}</button>
              )}
              {draft && i.type === 'hotel' && (
                <button type="button" className="btn-quiet px-4! py-1! text-base" aria-label={c.actionFor(c.changeHotel, i.label)} disabled={busy} onClick={() => open({ kind: 'hotel' })}>{c.changeHotel}</button>
              )}
              {draft && i.type === 'intercity' && (
                <button type="button" className="btn-quiet px-4! py-1! text-base" aria-label={c.actionFor(c.changeTransport, i.label)}
                  disabled={busy} onClick={() => open({ kind: 'transport', direction: i.start === outboundStart ? 'outbound' : 'return' })}>{c.changeTransport}</button>
              )}
            </div>
          </div>
        </div>
      )}
    </li>
  )
}
