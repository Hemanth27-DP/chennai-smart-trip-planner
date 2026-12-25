import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Link, useParams } from 'react-router'
import { api, type Feasibility, type PlanSummary, type TripDetail } from '../api/client'
import { BudgetTag, Costs } from '../components/Costs'
import { ErrorState, FormError, Loading, Notice, Sample } from '../components/ui'
import { copy } from '../copy'
import { formatDay, formatTime, money } from '../format'

export function TripPage() {
  const id = Number(useParams().id)
  const qc = useQueryClient()
  const trip = useQuery({ queryKey: ['trip', id], queryFn: () => api.trip(id) })
  const build = useMutation({
    mutationFn: () => api.generate(id),
    onSuccess: (t) => qc.setQueryData(['trip', id], t),
  })
  if (trip.error) return <div className="page"><ErrorState error={trip.error} retry={() => void trip.refetch()} /></div>
  if (!trip.data) return <div className="page"><Loading /></div>
  const t = trip.data
  return (
    <div className="page">
      <h1>{copy.trip.heading(t.origin, t.city_name)}</h1>
      <p className="mt-3 flex flex-wrap items-center gap-x-4 text-lg">
        <span>{formatDay(t.depart_date)} – {formatDay(t.return_date)}, {copy.people(t.group_size)}</span>
        {t.status === 'draft' && <Link className="btn-text" to={`/trips/${id}/edit`}>{copy.trip.change}</Link>}
      </p>
      {t.status === 'draft' && t.feasibility.warnings.map((w) => <div key={w} className="mt-3"><Notice>{w}</Notice></div>)}
      <div className="mt-8">
        {build.isPending ? (
          <div className="panel p-8" role="status">
            <h2>{copy.trip.building}</h2>
            <p className="mt-2 text-muted">{copy.trip.buildingNote}</p>
          </div>
        ) : t.plans.length ? (
          <Compare trip={t} />
        ) : (
          <Budget f={t.feasibility} trip={t} build={() => build.mutate()} error={build.error} />
        )}
      </div>
    </div>
  )
}

function Budget({ f, trip, build, error }: { f: Feasibility; trip: TripDetail; build: () => void; error: Error | null }) {
  const c = copy.trip
  if (!f.possible)
    return (
      <section className="panel max-w-2xl p-6 sm:p-8">
        <h2>{c.impossibleTitle}</h2>
        <p className="mt-3">{c.impossible}</p>
        <Link className="btn-primary mt-6" to={`/trips/${trip.id}/edit`}>{c.change}</Link>
      </section>
    )
  const min = money(f.minimum ?? 0)
  return (
    <section className="panel max-w-2xl p-6 sm:p-8" aria-labelledby="budget-result">
      <h2 id="budget-result">{f.feasible ? c.feasibleTitle : c.infeasibleTitle}</h2>
      <p className="mt-3 text-lg">
        {f.feasible ? c.feasible(min, money(trip.budget - (f.minimum ?? 0))) : c.infeasible(min, money(f.shortfall))}
      </p>
      <dl className="mt-5 tabular-nums">
        <div className="flex justify-between gap-3 border-b border-line py-2"><dt>{c.minimumRow(copy.mode(f.mode ?? ''))} <Sample /></dt><dd>{money(f.intercity)}</dd></div>
        <div className="flex justify-between gap-3 border-b border-line py-2"><dt>{c.hotelRow(f.nights)} {f.nights > 0 && <Sample />}</dt><dd>{money(f.hotel)}</dd></div>
        <div className="flex justify-between gap-3 py-2 font-bold"><dt>{c.minimum}</dt><dd>{min}</dd></div>
      </dl>
      <p className="text-base text-muted">{c.minimumNote}</p>
      <div className="mt-6 space-y-4">
        <FormError error={error} />
        {f.feasible ? (
          <button type="button" className="btn-primary px-8 text-lg" onClick={build}>{c.build}</button>
        ) : (
          <Link className="btn-primary" to={`/trips/${trip.id}/edit`}>{c.change}</Link>
        )}
      </div>
    </section>
  )
}

function Compare({ trip }: { trip: TripDetail }) {
  const c = copy.trip
  return (
    <section>
      <h2>{c.compareTitle}</h2>
      <p className="mt-2">{c.compareLead(money(trip.budget))}</p>
      <div className={`mt-6 grid gap-6 ${trip.plans.length > 2 ? 'lg:grid-cols-3' : 'md:grid-cols-2'}`}>
        {trip.plans.map((p) => <PlanCard key={p.id} plan={p} />)}
      </div>
      {trip.unavailable_modes.map((m) => (
        <p key={m.mode} className="mt-4 text-muted">{c.unavailable(copy.mode(m.mode))} {m.reason}</p>
      ))}
    </section>
  )
}

function PlanCard({ plan }: { plan: PlanSummary }) {
  const c = copy.trip
  const mode = copy.mode(plan.transport_mode)
  return (
    <article className="panel flex flex-col p-5 sm:p-6" data-testid={`plan-${plan.transport_mode}`}>
      <h3 className="font-display text-2xl font-normal text-bay-900">{c.planTitle(mode)}</h3>
      <p className="mt-2 text-3xl font-bold tabular-nums">{money(plan.total_cost)}</p>
      <BudgetTag plan={plan} />
      <dl className="mt-4 grid grid-cols-[auto_1fr] gap-x-4 gap-y-1">
        <dt className="text-muted">{c.leaves}</dt>
        <dd>{formatDay(plan.outbound.arrives)}, {formatTime(plan.outbound.arrives)}</dd>
        <dt className="text-muted">{c.returns}</dt>
        <dd>{formatDay(plan.inbound.departs)}, {formatTime(plan.inbound.departs)}</dd>
        <dt className="text-muted">{c.hotel}</dt>
        <dd>{plan.hotel ? `${plan.hotel.name}${plan.hotel.breakfast_included ? `, ${c.breakfast}` : ''}` : c.noHotel}</dd>
      </dl>
      <div className="mt-4"><Costs plan={plan} /></div>
      <h4 className="mt-5 font-bold">{c.places(plan.places.length)}</h4>
      <p className="mb-6 text-muted">{plan.places.map((p) => p.name).join(', ') || c.noPlaces}</p>
      <Link to={`/plans/${plan.id}`} className="btn-primary mt-auto">{c.open(mode)}</Link>
    </article>
  )
}
