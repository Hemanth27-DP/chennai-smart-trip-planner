import { useIsMutating, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { Link, useParams } from 'react-router'
import { api, type Direction, type Item, type Place, type Plan } from '../api/client'
import { BudgetBar, Costs } from '../components/Costs'
import { ClipDialog } from '../components/Clip'
import { GuideDialog } from '../components/GuideDialog'
import { Icon, type IconName } from '../components/Icon'
import { PageHead } from '../components/PageHead'
import { PhotoStrip, PlacePhoto } from '../components/Photo'
import { AddDialog, HotelDialog, ModeSwitch, SwapDialog, TransportDialog } from '../components/EditDialogs'
import { ErrorState, Est, FormError, Loading, Sample } from '../components/ui'
import { copy } from '../copy'
import { addDays, formatDay, formatLongDay, formatTime, money } from '../format'

type Open = { kind: 'guide'; place: Place } | { kind: 'clip'; place: Place } | { kind: 'hotel' } | { kind: 'add' } | { kind: 'swap'; item: Item } | { kind: 'transport'; direction: Direction } | null

export function PlanPage() {
  const id = Number(useParams().id)
  const qc = useQueryClient()
  const [open, setOpen] = useState<Open>(null)
  const [said, setSaid] = useState<{ total: string; dropped: string } | null>(null)
  const plan = useQuery({ queryKey: ['plan', id], queryFn: () => api.plan(id) })
  const update = (p: Plan, asked: string[] = []) => {
    const old = plan.data!
    const gone = old.places.filter((x) => !p.places.some((y) => y.id === x.id) && !asked.includes(x.name)).map((x) => x.name)
    setSaid({ total: copy.plan.totalNow(money(old.total_cost), money(p.total_cost)), dropped: gone.length ? copy.plan.dropped(gone.join(', ')) : '' })
    qc.setQueryData(['plan', id], p)
    void qc.invalidateQueries({ queryKey: ['trip', p.trip_id] })
    void qc.invalidateQueries({ queryKey: ['modes', id] })
    for (const key of ['alternatives', 'transport', 'hotels', 'add']) qc.removeQueries({ queryKey: [key, id] })
    setOpen(null)
  }
  const rest = useMutation({ mutationFn: (item: Item) => api.rest(id, item.id), onSuccess: (p, item) => update(p, [item.label]) })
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
      <PageHead title={copy.plan.title(copy.mode(p.transport_mode))}
        before={<Link className="btn-text text-white! decoration-saffron!" to={`/trips/${p.trip_id}`}>{copy.plan.back}</Link>}>
        <p>{formatDay(p.outbound.departs)} – {formatDay(p.inbound.arrives)}. {copy.trip.places(p.places.length)}{p.hotel && `. ${p.hotel.name}, ${p.hotel.area}`}</p>
      </PageHead>
      {p.places.some((x) => x.photo) && <PhotoStrip places={p.places} max={4} className="h-44 sm:h-72" />}
      <nav aria-label={copy.plan.days} className="sticky top-0 z-10 border-b border-line bg-white">
        <ul className="mx-auto flex max-w-6xl gap-2 overflow-x-auto px-4 py-2 sm:px-6">
          {days.map((d) => (
            <li key={d}><a className="chip" href={`#day-${d}`}>{d === 0 ? copy.plan.travelDay : copy.plan.day(d)}
              <span className="font-normal text-muted">{formatDay(dateOf(d))}</span></a></li>
          ))}
        </ul>
      </nav>
      <div className="page pt-8! pb-28! lg:pb-12!">
        <div role="status" className="sticky top-16 z-10">
          {said && (
            <div className="mb-6 flex items-start justify-between gap-4 rounded-xl bg-bay-900 px-4 py-3 text-white shadow-lg">
              <p><strong>{copy.plan.updated}.</strong> {said.total} {said.dropped}</p>
              <button type="button" className="shrink-0 font-semibold underline underline-offset-4" onClick={() => setSaid(null)}>{copy.close}</button>
            </div>
          )}
        </div>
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
        <div className="grid items-start gap-10 lg:grid-cols-[1fr_21rem]">
          <div>
            <FormError error={rest.error} />
            {days.map((d) => (
              <Day key={d} day={d} date={dateOf(d)} serviceOf={(i) => (i.start === p.outbound.departs ? p.outbound : p.inbound).name} mode={p.transport_mode} items={p.items.filter((i) => i.day === d)}
                draft={draft} busy={saving} outboundStart={p.outbound.departs} open={setOpen} rest={(i) => rest.mutate(i)} />
            ))}
            <p className="mt-6 text-muted">{copy.plan.unverified}{(p.outbound.source === 'timetable' || p.inbound.source === 'timetable') && ` ${copy.plan.timetable}`}</p>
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

function Day({ day, date, serviceOf, mode, items, draft, busy, outboundStart, open, rest }: {
  day: number; date: string; serviceOf: (i: Item) => string; mode: string; items: Item[]; draft: boolean; busy: boolean; outboundStart: string; open: (o: Open) => void; rest: (i: Item) => void
}) {
  return (
    <section className="mb-10" aria-labelledby={`day-${day}`}>
      <h2 id={`day-${day}`}>
        {day === 0 ? copy.plan.travelDay : copy.plan.day(day)}
        <span className="ml-3 font-sans text-lg text-muted">{formatLongDay(date)}</span>
      </h2>
      <ol className="mt-5">
        {items.map((i) => (
          <Stop key={i.id} item={i} service={i.type === 'intercity' ? serviceOf(i) : undefined} mode={mode} draft={draft} busy={busy} outboundStart={outboundStart} open={open} rest={rest} />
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

function Stop({ item: i, service, mode, draft, busy, outboundStart, open, rest }: {
  item: Item; service?: string; mode: string; draft: boolean; busy: boolean; outboundStart: string; open: (o: Open) => void; rest: (i: Item) => void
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
            {service && <p className="font-semibold">{service}</p>}
            <p className="text-muted">
              {i.detail}
              {(i.type === 'hotel' || i.type === 'intercity') && <> <Sample /></>}
            </p>
            <div className="flex flex-wrap gap-x-5">
              {poi && (
                <button type="button" className="btn-text" aria-label={c.actionFor(c.guide, i.label)} onClick={() => open({ kind: 'guide', place: poi })}>{c.guide}</button>
              )}
              {poi?.clip && (
                <button type="button" className="btn-text" aria-label={c.actionFor(copy.clip.watch, i.label)} onClick={() => open({ kind: 'clip', place: poi })}>{copy.clip.watch}</button>
              )}
              {draft && poi && (
                <>
                  <button type="button" className="btn-text" aria-label={c.actionFor(c.swap, i.label)} disabled={busy} onClick={() => open({ kind: 'swap', item: i })}>{c.swap}</button>
                  <button type="button" className="btn-text" aria-label={c.actionFor(c.rest, i.label)} disabled={busy} onClick={() => rest(i)}>{c.rest}</button>
                </>
              )}
              {draft && i.type === 'rest' && !i.is_lunch && (
                <button type="button" className="btn-text" disabled={busy} onClick={() => open({ kind: 'swap', item: i })}>{c.fill}</button>
              )}
              {draft && i.type === 'hotel' && (
                <button type="button" className="btn-text" aria-label={c.actionFor(c.changeHotel, i.label)} disabled={busy} onClick={() => open({ kind: 'hotel' })}>{c.changeHotel}</button>
              )}
              {draft && i.type === 'intercity' && (
                <button type="button" className="btn-text" aria-label={c.actionFor(c.changeTransport, i.label)}
                  disabled={busy} onClick={() => open({ kind: 'transport', direction: i.start === outboundStart ? 'outbound' : 'return' })}>{c.changeTransport}</button>
              )}
            </div>
          </div>
        </div>
      )}
    </li>
  )
}
