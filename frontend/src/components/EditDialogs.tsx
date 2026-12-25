import { useMutation, useQuery } from '@tanstack/react-query'
import { api, type Direction, type Item, type Plan } from '../api/client'
import { copy } from '../copy'
import { formatDay, formatTime, money, signedMoney } from '../format'
import { PlacePhoto } from './Photo'
import { Dialog, ErrorState, FormError, Loading, Sample } from './ui'

const c = copy.plan
const change = (n: number) => (Math.round(n) ? signedMoney(n) : c.noCostChange)

export function SwapDialog({ plan, item, onDone, onClose }: { plan: Plan; item: Item; onDone: (p: Plan) => void; onClose: () => void }) {
  const options = useQuery({
    queryKey: ['alternatives', plan.id, item.id],
    queryFn: () => api.alternatives(plan.id, item.id),
    staleTime: 0,
  })
  const swap = useMutation({ mutationFn: (poi: number) => api.swap(plan.id, item.id, poi), onSuccess: onDone })
  return (
    <Dialog title={item.type === 'poi' ? c.swapTitle(item.label) : c.fillTitle} onClose={onClose}>
      <FormError error={swap.error} />
      {options.error ? (
        <ErrorState error={options.error} retry={() => void options.refetch()} />
      ) : !options.data ? (
        <Loading />
      ) : options.data.options.length === 0 ? (
        <p>{options.data.reason}</p>
      ) : (
        <>
          <p className="text-muted">{c.swapLead}</p>
          <ul className="mt-4 space-y-3">
            {options.data.options.map((o) => (
              <li key={o.poi.id} className="panel flex flex-wrap items-center gap-4 p-3">
                <PlacePhoto place={o.poi} className="size-20 shrink-0 rounded-xl" />
                <div className="min-w-0 grow basis-40">
                  <h3>{o.poi.name}</h3>
                  <p className="text-base text-muted">
                    {formatTime(o.start)} – {formatTime(o.end)}. {c.fromPrevious(o.travel_minutes)}.
                  </p>
                  <p className="text-base">{change(o.cost_change)}</p>
                </div>
                <button type="button" className="btn-quiet" disabled={swap.isPending} aria-label={c.actionFor(c.swapPick, o.poi.name)}
                  onClick={() => swap.mutate(o.poi.id)}>
                  {c.swapPick}
                </button>
              </li>
            ))}
          </ul>
        </>
      )}
    </Dialog>
  )
}

export function TransportDialog({ plan, direction, onDone, onClose }: {
  plan: Plan; direction: Direction; onDone: (p: Plan) => void; onClose: () => void
}) {
  const options = useQuery({
    queryKey: ['transport', plan.id, direction],
    queryFn: () => api.transport(plan.id, direction),
    staleTime: 0,
  })
  const swap = useMutation({ mutationFn: (id: number) => api.swapTransport(plan.id, direction, id), onSuccess: onDone })
  return (
    <Dialog title={c.transportTitle[direction]} onClose={onClose}>
      <FormError error={swap.error} />
      {options.error ? (
        <ErrorState error={options.error} retry={() => void options.refetch()} />
      ) : !options.data ? (
        <Loading />
      ) : (
        <>
          <p className="text-muted">{c.transportLead} <Sample /></p>
          <ul className="mt-4 space-y-3">
            {options.data.map(({ option: o, ...x }) => {
              const name = `${copy.mode(o.mode)}, ${formatDay(o.departs)}, ${formatTime(o.departs)}`
              return (
                <li key={o.id} className={`panel flex flex-wrap items-center justify-between gap-3 p-4 ${x.selected ? 'border-bay-700 bg-bay-100' : ''}`}>
                  <div className="min-w-0 basis-64 grow">
                    <h3>{name}</h3>
                    <p className="text-base text-muted">
                      {copy.trip.leaves} {formatDay(o.arrives)}, {formatTime(o.arrives)}. {c.perPerson(money(o.price_pp))}.
                    </p>
                    <p className="text-base">{x.selected ? c.selected : x.fits ? change(x.cost_change) : x.reason}</p>
                  </div>
                  {!x.selected && x.fits && (
                    <button type="button" className="btn-quiet" disabled={swap.isPending} aria-label={c.actionFor(c.swapPick, name)}
                      onClick={() => swap.mutate(o.id)}>
                      {c.swapPick}
                    </button>
                  )}
                </li>
              )
            })}
          </ul>
        </>
      )}
    </Dialog>
  )
}
