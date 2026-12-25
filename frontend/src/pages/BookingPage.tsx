import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { Link, useParams } from 'react-router'
import { ApiError, api, type Booking, type BookingStep } from '../api/client'
import { PageHead } from '../components/PageHead'
import { ErrorState, FormError, Loading, Notice } from '../components/ui'
import { copy } from '../copy'

export function BookingPage() {
  const c = copy.booking
  const id = Number(useParams().id)
  const booking = useQuery({ queryKey: ['booking', id], queryFn: () => api.booking(id) })
  if (booking.error instanceof ApiError && booking.error.status === 409)
    return (
      <div className="page">
        <h1>{c.title}</h1>
        <p className="mt-3">{c.needsChoice}</p>
        <Link className="btn-primary mt-6" to={`/trips/${id}`}>{copy.plan.back}</Link>
      </div>
    )
  if (booking.error) return <div className="page"><ErrorState error={booking.error} retry={() => void booking.refetch()} /></div>
  if (!booking.data) return <div className="page"><Loading /></div>
  const { steps, plan } = booking.data
  const done = steps.filter((s) => s.done).length
  return (
    <>
      <PageHead title={c.title} width="max-w-3xl"><p>{c.lead}</p></PageHead>
      <div className="page max-w-3xl">
        <Notice>{c.cannotVerify}</Notice>
        <p role="status" className="mt-6 font-semibold">{done === steps.length ? c.allDone : c.progress(done, steps.length)}</p>
        <div aria-hidden="true" className="mt-2 h-2 overflow-hidden rounded-full bg-bay-100">
          <div className="h-full rounded-full bg-bay-700 transition-[width]" style={{ width: `${(done / steps.length) * 100}%` }} />
        </div>
        <ol className="mt-6 space-y-5">
          {steps.map((s, i) => <Step key={s.id} step={s} tripId={id} title={c.step(i + 1, steps.length, c.kinds[s.kind])} />)}
        </ol>
        <div className="mt-6 flex flex-wrap gap-x-6"><Link className="btn-text" to={`/plans/${plan.id}`}>{c.viewPlan}</Link> <Link className="btn-text" to={`/plans/${plan.id}`}>{copy.plan.reopen}</Link></div>
        <p className="mt-6 border-t border-line pt-5">
          {copy.feedback.prompt} <Link className="link" to="/feedback">{copy.footer.feedback}</Link>
        </p>
      </div>
    </>
  )
}

function Step({ step: s, tripId, title }: { step: BookingStep; tripId: number; title: string }) {
  const c = copy.booking
  const qc = useQueryClient()
  const [checked, setChecked] = useState(s.done)
  const tick = useMutation({
    mutationFn: (done: boolean) => api.tick(s.id, done),
    scope: { id: `step-${s.id}` }, // quick double clicks are saved in order
    onError: () => setChecked(s.done),
    onSuccess: (next) => {
      qc.setQueryData<Booking>(['booking', tripId], (b) => b && { ...b, steps: b.steps.map((x) => (x.id === next.id ? next : x)) })
      void qc.invalidateQueries({ queryKey: ['trips'] })
    },
  })
  return (
    <li className={`panel p-5 sm:p-6 ${checked ? 'border-bay-700 bg-bay-100' : ''}`}>
      <h2 className="text-2xl!">{title}</h2>
      <p className="font-semibold">{s.label}</p>
      <p className="mt-2 text-muted">{s.prefilled ? c.prefilled : c.notPrefilled}</p>
      <h3 className="mt-4 text-base!">{c.details}</h3>
      <dl aria-label={c.details} className="mt-1 rounded-xl border border-line bg-white p-4 grid grid-cols-[minmax(6.5rem,38%)_1fr] gap-x-4 gap-y-1">
        {s.details.map((d) => (
          <div key={d.label} className="contents">
            <dt className="text-muted">{d.label}</dt>
            <dd className="font-semibold">{d.value}</dd>
          </div>
        ))}
      </dl>
      <div className="mt-4 flex flex-wrap items-center gap-x-8 gap-y-3">
        <a className="btn-quiet" href={s.deep_link} target="_blank" rel="noopener noreferrer">
          {c.open} <span className="sr-only">: {s.vendor}, {c.newTab}</span>
        </a>
        <span className="text-base text-muted">{c.opens(s.vendor)}</span>
        <label className="flex min-h-11 cursor-pointer items-center gap-3 font-semibold">
          <input type="checkbox" className="size-6 shrink-0 accent-bay-700" checked={checked}
            onChange={(e) => {
              setChecked(e.target.checked)
              tick.mutate(e.target.checked)
            }} />
          {c.mark} <span className="sr-only">: {s.label}</span>
        </label>
      </div>
      {tick.error && <div className="mt-3"><FormError error={tick.error} /></div>}
    </li>
  )
}
