import { useMutation, useQuery, type UseMutationResult, type UseQueryResult } from '@tanstack/react-query'
import { type ReactNode, useState } from 'react'
import { api, type Direction, type Item, type Meta, type Place, type Plan } from '../api/client'
import { copy } from '../copy'
import { tierRange } from '../details'
import { formatDay, formatTime, money } from '../format'
import { Icon } from './Icon'
import { PlacePhoto } from './Photo'
import { Dialog, ErrorState, Field, FormError, Loading, Sample, Tag } from './ui'

const c = copy.plan
type Props = { plan: Plan; onDone: (p: Plan) => void; onClose: () => void }

/** What a choice does to the total and to the rest of the plan, said before it is made. */
export function Effect({ cost, over, notes = [] }: { cost: number; over: boolean; notes?: (string | false | undefined)[] }) {
  const said = [over && c.overBudget, ...notes].filter(Boolean) as string[]
  return (
    <p className="text-base leading-snug">
      <strong className={cost > 0 ? 'text-clay-dark' : 'text-bay-700'}>{!Math.round(cost) ? c.noCostChange : cost > 0 ? c.more(money(cost)) : c.less(money(-cost))}</strong>
      {said.map((s) => <span key={s} className="block text-muted">{s}.</span>)}
    </p>
  )
}

function Choices<T>({ title, lead, options, change, onClose, children }: {
  title: string; lead: ReactNode; options: UseQueryResult<T>; change: UseMutationResult<Plan, Error, number>; onClose: () => void; children: (data: T) => ReactNode
}) {
  return (
    <Dialog wide title={title} onClose={onClose}>
      <FormError error={change.error} />
      {options.error ? (
        <ErrorState error={options.error} retry={() => void options.refetch()} />
      ) : options.data === undefined ? (
        <Loading />
      ) : (
        <>
          <p className="text-muted">{lead}</p>
          {children(options.data)}
        </>
      )}
      {change.isPending && <p role="status" className="sticky bottom-0 mt-4 rounded-xl bg-bay-900 px-4 py-3 font-semibold text-white">{c.switching}</p>}
    </Dialog>
  )
}

type PlaceRow = { poi: Place; matches: boolean; text: string; effect: ReactNode }

function PlaceList({ rows, busy, pick }: { rows: PlaceRow[]; busy: boolean; pick: (id: number) => void }) {
  const [find, setFind] = useState('')
  const words = find.trim().toLowerCase()
  const shown = rows.filter((r) => r.poi.name.toLowerCase().includes(words))
  return (
    <>
      {rows.length > 6 && (
        <div className="mt-4">
          <Field label={c.find}>{(p) => <input {...p} type="search" className="input" autoComplete="off" value={find} onChange={(e) => setFind(e.target.value)} />}</Field>
        </div>
      )}
      {!shown.length && <p role="status" className="mt-4">{c.noneFound}</p>}
      <ul className="mt-4 space-y-3">
        {shown.map((r) => (
          <li key={r.poi.id} className="panel flex flex-wrap items-center gap-4 p-3">
            <PlacePhoto place={r.poi} className="size-20 shrink-0 rounded-xl sm:h-24 sm:w-32" />
            <div className="min-w-0 grow basis-44">
              <h3>{r.poi.name}</h3>
              <p className="text-base text-muted">{r.text}</p>
              {r.effect}
              {r.matches && <Tag tone="bay">{c.matches}</Tag>}
            </div>
            <button type="button" className="btn-quiet max-sm:w-full" disabled={busy} aria-label={c.actionFor(c.swapPick, r.poi.name)} onClick={() => pick(r.poi.id)}>
              {c.swapPick}
            </button>
          </li>
        ))}
      </ul>
    </>
  )
}

export function SwapDialog({ plan, item, onDone, onClose }: Props & { item: Item }) {
  const options = useQuery({ queryKey: ['alternatives', plan.id, item.id], queryFn: () => api.alternatives(plan.id, item.id), staleTime: 0 })
  const swap = useMutation({ mutationFn: (poi: number) => api.swap(plan.id, item.id, poi), onSuccess: (p) => onDone(p) })
  return (
    <Choices title={item.type === 'poi' ? c.swapTitle(item.label) : c.fillTitle} lead={c.swapLead} options={options} change={swap} onClose={onClose}>
      {(d) => d.options.length ? (
        <PlaceList busy={swap.isPending} pick={swap.mutate} rows={d.options.map((o) => ({
          poi: o.poi, matches: o.matches, text: `${formatTime(o.start)} – ${formatTime(o.end)}. ${c.fromPrevious(o.travel_minutes)}.`,
          effect: <Effect cost={o.cost_change} over={o.over_budget} notes={[o.rearranges && c.rearranges]} />,
        }))} />
      ) : <p className="mt-4 font-semibold">{d.reason}</p>}
    </Choices>
  )
}

export function AddDialog({ plan, onDone, onClose }: Props) {
  const options = useQuery({ queryKey: ['add', plan.id], queryFn: () => api.addChoices(plan.id), staleTime: 0 })
  const add = useMutation({ mutationFn: (poi: number) => api.addPlace(plan.id, poi), onSuccess: (p) => onDone(p) })
  return (
    <Choices title={c.addTitle} lead={c.addLead} options={options} change={add} onClose={onClose}>
      {(list) => (
        <PlaceList busy={add.isPending} pick={add.mutate} rows={list.map((o) => ({
          poi: o.poi, matches: o.matches, text: `${o.poi.area}. ${o.day === null ? c.noRoom : c.onDay(o.day)}.`,
          effect: o.cost_change !== null && <Effect cost={o.cost_change} over={o.over_budget} />,
        }))} />
      )}
    </Choices>
  )
}

export function TransportDialog({ plan, direction, onDone, onClose }: Props & { direction: Direction }) {
  const options = useQuery({ queryKey: ['transport', plan.id, direction], queryFn: () => api.transport(plan.id, direction), staleTime: 0 })
  const swap = useMutation({ mutationFn: (id: number) => api.swapTransport(plan.id, direction, id), onSuccess: (p) => onDone(p) })
  const [mode, setMode] = useState('')
  return (
    <Choices title={c.transportTitle[direction]} lead={<>{c.transportLead} <Sample /></>} options={options} change={swap} onClose={onClose}>
      {(list) => {
        const modes = [...new Set(list.map((x) => x.option.mode))]
        return (
          <>
            {modes.length > 1 && (
              <div role="group" aria-label={c.travelBy} className="mt-4 flex flex-wrap gap-2">
                {['', ...modes].map((m) => (
                  <button key={m} type="button" aria-pressed={mode === m} onClick={() => setMode(m)}
                    className={`chip ${mode === m ? 'border-bay-900 bg-bay-900 text-white hover:bg-bay-900' : ''}`}>
                    {m ? copy.mode(m) : copy.places.all}
                  </button>
                ))}
              </div>
            )}
            <ul className="mt-4 space-y-3">
              {list.filter((x) => !mode || x.option.mode === mode).map(({ option: o, ...x }) => {
                const name = `${copy.mode(o.mode)}, ${formatDay(o.departs)}, ${formatTime(o.departs)}`
                return (
                  <li key={o.id} className={`panel flex flex-wrap items-center gap-x-4 gap-y-3 p-4 ${x.selected ? 'border-bay-700 bg-bay-100' : ''}`}>
                    <Icon name={o.mode} className="size-7 text-clay" />
                    <div className="min-w-0 grow basis-52">
                      <h3>{name}</h3>
                      {o.name && <p className="text-base font-semibold">{o.name}</p>}
                      <p className="text-base text-muted">
                        {copy.trip.leaves} {formatDay(o.arrives)}, {formatTime(o.arrives)}. {c.perPerson(money(o.price_pp))}{o.fare_class && `, ${o.fare_class}`}.
                      </p>
                      {x.selected ? <p className="font-semibold text-bay-700">{c.selected}</p> : x.fits ? (
                        <Effect cost={x.cost_change} over={x.over_budget} notes={[x.rearranges && c.rearrangesDays, x.drops.length > 0 && c.drops(x.drops.join(', '))]} />
                      ) : <p className="text-base">{x.reason}</p>}
                    </div>
                    {!x.selected && x.fits && (
                      <button type="button" className="btn-quiet max-sm:w-full" disabled={swap.isPending} aria-label={c.actionFor(c.swapPick, name)} onClick={() => swap.mutate(o.id)}>
                        {c.swapPick}
                      </button>
                    )}
                  </li>
                )
              })}
            </ul>
            {list.some((x) => x.option.source === 'timetable') && <p className="mt-4 text-base text-muted">{c.timetable}</p>}
          </>
        )
      }}
    </Choices>
  )
}

export function HotelDialog({ plan, onDone, onClose }: Props) {
  const options = useQuery({ queryKey: ['hotels', plan.id], queryFn: () => api.hotels(plan.id), staleTime: 0 })
  const meta = useQuery<Meta>({ queryKey: ['meta'], queryFn: api.meta })
  const change = useMutation({ mutationFn: (id: number) => api.changeHotel(plan.id, id), onSuccess: (p) => onDone(p) })
  return (
    <Choices title={c.hotelTitle} lead={<>{c.hotelLead} <Sample /></>} options={options} change={change} onClose={onClose}>
      {(list) => (meta.data?.hotel_tiers ?? []).map((t) => ({ t, hotels: list.filter((x) => x.hotel.tier === t.slug) })).filter((g) => g.hotels.length).map(({ t, hotels }) => (
        <section key={t.slug} className="mt-6" aria-label={t.label}>
          <h3 className="text-xl!">{t.label} <span className="ml-1 text-base font-normal text-muted">{tierRange(t)}</span></h3>
          <ul className="mt-3 space-y-3">
            {hotels.map(({ hotel: h, ...x }) => (
              <li key={h.id} className={`panel flex flex-wrap items-center gap-x-4 gap-y-3 p-4 ${x.selected ? 'border-bay-700 bg-bay-100' : ''}`}>
                <div className="min-w-0 grow basis-52">
                  <h4 className="font-bold">{h.name}</h4>
                  <p className="text-base text-muted">
                    {h.area}. {c.perNight(money(h.price_per_night), x.rooms)}{h.breakfast_included && `, ${copy.trip.breakfast}`}.
                  </p>
                  {x.selected ? <p className="font-semibold text-bay-700">{c.selected}</p> : (
                    <Effect cost={x.cost_change} over={x.over_budget} notes={[x.drops.length > 0 && c.drops(x.drops.join(', '))]} />
                  )}
                </div>
                {!x.selected && (
                  <button type="button" className="btn-quiet max-sm:w-full" disabled={change.isPending} aria-label={c.actionFor(c.swapPick, h.name)} onClick={() => change.mutate(h.id)}>
                    {c.swapPick}
                  </button>
                )}
              </li>
            ))}
          </ul>
        </section>
      ))}
    </Choices>
  )
}

/** Train, bus and flight next to each other, each with the total the trip would come to. */
export function ModeSwitch({ plan, onDone }: { plan: Plan; onDone: (p: Plan) => void }) {
  const modes = useQuery({ queryKey: ['modes', plan.id], queryFn: () => api.modes(plan.id), staleTime: 0 })
  const change = useMutation({ mutationFn: (mode: string) => api.changeMode(plan.id, mode), onSuccess: (p) => onDone(p) })
  if (modes.error) return <ErrorState error={modes.error} retry={() => void modes.refetch()} />
  if (!modes.data) return <Loading rows={1} />
  const busy = change.isPending || modes.isFetching // after any edit the prices here are worked out again
  return (
    <>
      <FormError error={change.error} />
      {/* While busy only the buttons fade: fading the text too would make it hard to read */}
      <ul aria-label={c.travelBy} aria-busy={busy} className="grid gap-3 md:grid-cols-3">
        {modes.data.map((m) => (
          <li key={m.mode} data-testid={`mode-${m.mode}`} className={`flex flex-col rounded-2xl border-2 p-4 ${m.selected ? 'border-bay-700 bg-bay-100' : 'border-line bg-white'}`}>
            <h3 className="flex items-center gap-2"><Icon name={m.mode} className="size-6 text-clay" /> {copy.mode(m.mode)}</h3>
            {m.reason ? <p className="mt-1 text-base text-muted">{m.reason}</p> : (
              <>
                <p className="mt-1 text-xl font-bold tabular-nums">{money(m.total ?? 0)}</p>
                {m.selected ? <p className="text-base">{c.selected}</p> : (
                  <Effect cost={m.cost_change} over={m.over_budget} notes={[c.modePlaces(m.places), m.drops.length > 0 && c.drops(m.drops.join(', '))]} />
                )}
              </>
            )}
            {!m.selected && !m.reason && (
              <button type="button" className="btn-quiet mt-auto w-full translate-y-1 px-3!" disabled={busy} onClick={() => change.mutate(m.mode)}>
                <Icon name="swap" /> {change.isPending && change.variables === m.mode ? c.switching : c.switchTo(copy.mode(m.mode))}
              </button>
            )}
          </li>
        ))}
      </ul>
    </>
  )
}
