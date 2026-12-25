import { useQuery } from '@tanstack/react-query'
import { Link } from 'react-router'
import { api, type Trip } from '../api/client'
import { PageHead } from '../components/PageHead'
import { ErrorState, Loading, Tag } from '../components/ui'
import { copy } from '../copy'
import { formatDay, money } from '../format'

const GROUPS = ['confirmed', 'draft', 'completed'] as const

export function MyTrips() {
  const c = copy.trips
  const trips = useQuery({ queryKey: ['trips'], queryFn: api.trips })
  return (
    <>
      <PageHead title={c.title} width="max-w-4xl">
        {!!trips.data?.length && <Link className="btn-primary mt-2" to="/plan">{copy.nav.plan}</Link>}
      </PageHead>
      <div className="page max-w-4xl">
        {trips.error ? (
          <ErrorState error={trips.error} retry={() => void trips.refetch()} />
        ) : !trips.data ? (
          <Loading />
        ) : trips.data.length === 0 ? (
          <div className="panel p-8">
            <h2>{c.emptyTitle}</h2>
            <p className="mt-2">{c.empty}</p>
            <Link className="btn-primary mt-6" to="/plan">{copy.nav.plan}</Link>
          </div>
        ) : (
          GROUPS.map((status) => ({ status, list: trips.data.filter((t) => t.status === status) })).filter((g) => g.list.length).map((g) => (
            <section key={g.status} className="mb-10" aria-labelledby={`trips-${g.status}`}>
              <h2 id={`trips-${g.status}`}>{c.groups[g.status]} <span className="ml-1 font-sans text-lg text-muted">{g.list.length}</span></h2>
              <ul className="mt-4 space-y-4">{g.list.map((t) => <Row key={t.id} trip={t} />)}</ul>
            </section>
          ))
        )}
      </div>
    </>
  )
}

function Row({ trip: t }: { trip: Trip }) {
  const c = copy.trips
  const [to, label] = {
    draft: [`/trips/${t.id}`, c.openDraft],
    confirmed: [`/trips/${t.id}/booking`, c.openConfirmed],
    completed: [`/plans/${t.confirmed_plan_id}`, c.openCompleted],
  }[t.status]
  const name = copy.trip.heading(t.origin, t.city_name)
  return (
    <li className="panel flex overflow-hidden">
      <p aria-hidden="true" className="grid w-20 shrink-0 content-center border-r-2 border-dashed border-white bg-bay-900 text-center text-white sm:w-28">
        <span className="font-display text-4xl leading-none sm:text-5xl">{Number(t.depart_date.slice(8))}</span>
        <span className="mt-1 font-semibold">{formatDay(t.depart_date).split(' ').at(-1)}</span>
      </p>
      <div className="flex grow flex-wrap items-center justify-between gap-x-6 gap-y-3 p-4 sm:p-5">
        <div>
          <h3 className="font-display text-2xl font-normal text-bay-900">{name}</h3>
          <p className="mt-1">{formatDay(t.depart_date)} – {formatDay(t.return_date)}, {copy.people(t.group_size)}, {money(t.budget)}</p>
          <p className="mt-2"><Tag tone={t.status === 'confirmed' ? 'bay' : t.status === 'draft' ? 'saffron' : 'sand'}>{c.status[t.status === 'confirmed' && !t.booked ? 'booking' : t.status]}</Tag></p>
        </div>
        <Link className="btn-quiet" to={to} aria-label={`${label}: ${name}, ${formatDay(t.depart_date)}`}>{label}</Link>
      </div>
    </li>
  )
}
