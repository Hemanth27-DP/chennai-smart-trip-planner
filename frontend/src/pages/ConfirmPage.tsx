import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Link, Navigate, useNavigate, useParams } from 'react-router'
import { api } from '../api/client'
import { Costs } from '../components/Costs'
import { PageHead } from '../components/PageHead'
import { PhotoStrip } from '../components/Photo'
import { ErrorState, FormError, Loading, Sample } from '../components/ui'
import { copy } from '../copy'
import { formatDay, formatTime } from '../format'

export function ConfirmPage() {
  const c = copy.confirm
  const id = Number(useParams().id)
  const qc = useQueryClient()
  const navigate = useNavigate()
  const plan = useQuery({ queryKey: ['plan', id], queryFn: () => api.plan(id) })
  const confirm = useMutation({
    mutationFn: () => api.confirm(id),
    onSuccess: (b) => {
      qc.setQueryData(['booking', b.trip.id], b)
      for (const key of [['plan', id], ['trip', b.trip.id], ['trips'], ['reminders']]) void qc.invalidateQueries({ queryKey: key })
      void navigate(`/trips/${b.trip.id}/booking`, { replace: true })
    },
  })
  if (plan.error) return <div className="page"><ErrorState error={plan.error} retry={() => void plan.refetch()} /></div>
  if (!plan.data) return <div className="page"><Loading /></div>
  const p = plan.data
  if (p.trip_status !== 'draft' && confirm.isIdle) return <Navigate to={`/trips/${p.trip_id}/booking`} replace />
  const leg = (t: typeof p.outbound) =>
    `${copy.mode(t.mode)}, ${formatDay(t.departs)} ${formatTime(t.departs)} – ${formatDay(t.arrives)} ${formatTime(t.arrives)}`
  return (
    <>
      <PageHead title={c.title} width="max-w-3xl"><p>{c.lead}</p></PageHead>
      <div className="page max-w-3xl">
        <div className="panel overflow-hidden">
          <PhotoStrip places={p.places} className="h-40 sm:h-52" />
          <div className="p-5 sm:p-7">
          <dl className="space-y-3">
            <div><dt className="font-semibold">{c.group}</dt><dd>{copy.people(p.group_size)}</dd></div>
            <div><dt className="font-semibold">{copy.trip.leaves} <Sample /></dt><dd>{leg(p.outbound)}</dd></div>
            <div><dt className="font-semibold">{copy.trip.returns} <Sample /></dt><dd>{leg(p.inbound)}</dd></div>
            {p.hotel && <div><dt className="font-semibold">{c.stay} <Sample /></dt><dd>{p.hotel.name}, {p.hotel.area}</dd></div>}
            <div><dt className="font-semibold">{c.places}</dt><dd>{p.places.map((x) => x.name).join(', ') || copy.trip.noPlaces}</dd></div>
          </dl>
          <div className="mt-5 border-t border-line pt-3"><Costs plan={p} budget={p.budget} /></div>
          </div>
        </div>
        <div className="mt-6 space-y-5">
          <FormError error={confirm.error} />
          <div className="flex flex-wrap items-center gap-6">
            <button type="button" className="btn-primary px-8" disabled={confirm.isPending} onClick={() => confirm.mutate()}>
              {confirm.isPending ? c.submitting : c.submit}
            </button>
            <Link className="btn-quiet" to={`/plans/${id}`}>{c.back}</Link>
          </div>
        </div>
      </div>
    </>
  )
}
