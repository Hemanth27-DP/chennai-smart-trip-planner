import { useQuery } from '@tanstack/react-query'
import { Link } from 'react-router'
import { api, type Trip } from '../api/client'
import { ErrorState, Loading, Tag } from '../components/ui'
import { copy } from '../copy'
import { formatDay, money } from '../format'

export function MyTrips() {
  const c = copy.trips
  const trips = useQuery({ queryKey: ['trips'], queryFn: api.trips })
  return (
    <div className="page max-w-4xl">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <h1>{c.title}</h1>
        {!!trips.data?.length && <Link className="btn-primary" to="/plan">{copy.nav.plan}</Link>}
      </div>
      <div className="mt-8">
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
          <ul className="space-y-4">{trips.data.map((t) => <Row key={t.id} trip={t} />)}</ul>
        )}
      </div>
    </div>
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
    <li className="panel flex flex-wrap items-center justify-between gap-x-6 gap-y-3 p-5">
      <div>
        <h2 className="text-2xl!">{name}</h2>
        <p className="mt-1">{formatDay(t.depart_date)} – {formatDay(t.return_date)}, {copy.people(t.group_size)}, {money(t.budget)}</p>
        <p className="mt-2"><Tag tone={t.status === 'confirmed' ? 'bay' : t.status === 'draft' ? 'saffron' : 'sand'}>{c.status[t.status]}</Tag></p>
      </div>
      <Link className="btn-quiet" to={to} aria-label={`${label}: ${name}, ${formatDay(t.depart_date)}`}>{label}</Link>
    </li>
  )
}
