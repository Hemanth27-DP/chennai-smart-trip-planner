import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { type FormEvent, useState } from 'react'
import { useNavigate, useParams } from 'react-router'
import { api, type City, type Meta, type TripDetail, type TripIn } from '../api/client'
import { ErrorState, Field, FormError, Loading, Notice } from '../components/ui'
import { copy } from '../copy'
import { addDays, daysBetween } from '../format'

const PACES = {
  relaxed: { density: 0.3, free_time: 1, variety: 0.4, fewer_transfers: 1 },
  balanced: { density: 0.8, free_time: 0.2, variety: 0.4, fewer_transfers: 1 },
  packed: { density: 1, free_time: 0, variety: 0.6, fewer_transfers: 0.4 },
}
type Pace = keyof typeof PACES

export function TripFormPage() {
  const id = useParams().id
  const meta = useQuery({ queryKey: ['meta'], queryFn: api.meta })
  const trip = useQuery({ queryKey: ['trip', Number(id)], queryFn: () => api.trip(Number(id)), enabled: !!id })
  const failed = meta.error ?? trip.error
  return (
    <div className="page max-w-3xl">
      <h1>{id ? copy.form.editTitle : copy.form.title}</h1>
      <div className="mt-6">
        {failed ? (
          <ErrorState error={failed} retry={() => void (meta.error ? meta.refetch() : trip.refetch())} />
        ) : meta.data && (!id || trip.data) ? (
          <TripForm meta={meta.data} existing={trip.data} />
        ) : (
          <Loading rows={4} />
        )}
      </div>
    </div>
  )
}

function initial(city: City, t?: TripDetail): TripIn {
  if (t)
    return {
      city: t.city, origin: t.origin, depart_date: t.depart_date, depart_time: t.depart_time, return_date: t.return_date,
      return_time: t.return_time, group_size: t.group_size, budget: t.budget, interests: t.interests,
      must_see_poi_ids: t.must_see_poi_ids, hotel_tier: t.hotel_tier, preferences: t.preferences,
    }
  return {
    city: city.slug, origin: city.origins[0], depart_date: addDays(city.today, 10), depart_time: '08:00',
    return_date: addDays(city.today, 12), return_time: '21:00', group_size: 2, budget: 0, interests: [],
    must_see_poi_ids: [], hotel_tier: 'any', preferences: PACES.balanced,
  }
}

function TripForm({ meta, existing }: { meta: Meta; existing?: TripDetail }) {
  const c = copy.form
  const navigate = useNavigate()
  const qc = useQueryClient()
  const [v, setV] = useState(() => initial(meta.cities[0], existing))
  const [tried, setTried] = useState(false)
  const city = meta.cities.find((x) => x.slug === v.city) ?? meta.cities[0]
  const places = useQuery({ queryKey: ['places', v.city], queryFn: () => api.places(v.city!) })
  const set = (patch: Partial<TripIn>) => setV((old) => ({ ...old, ...patch }))
  const save = useMutation({
    mutationFn: (t: TripIn) => (existing ? api.updateTrip(existing.id, t) : api.createTrip(t)),
    onSuccess: (t) => {
      qc.setQueryData(['trip', t.id], t)
      void qc.invalidateQueries({ queryKey: ['trips'] })
      void navigate(`/trips/${t.id}`)
    },
  })

  const errors = {
    interests: v.interests.length ? undefined : c.needInterest,
    budget: v.budget > 0 ? undefined : c.needBudget,
    returns: daysBetween(v.depart_date, v.return_date) >= 0 ? undefined : c.needReturn,
  }
  const shown: Partial<typeof errors> = tried ? errors : {}
  const pace = (Object.keys(PACES) as Pace[]).find((p) => PACES[p].density === v.preferences?.density) ?? 'balanced'
  const choices = (places.data ?? []).filter((p) => v.interests.includes(p.category))

  const submit = (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault()
    setTried(true)
    if (Object.values(errors).some(Boolean)) {
      requestAnimationFrame(() => document.querySelector<HTMLElement>('[aria-invalid="true"]')?.focus())
      return
    }
    save.mutate(v)
  }
  const toggle = (slug: string) => {
    const interests = v.interests.includes(slug) ? v.interests.filter((i) => i !== slug) : [...v.interests, slug]
    const keep = new Set((places.data ?? []).filter((p) => interests.includes(p.category)).map((p) => p.id))
    set({ interests, must_see_poi_ids: (v.must_see_poi_ids ?? []).filter((i) => keep.has(i)) })
  }
  const must = v.must_see_poi_ids ?? []
  const time = (label: string, key: 'depart_time' | 'return_time') => (
    <Field label={label}>
      {(p) => (
        <select {...p} className="input" value={v[key]} onChange={(e) => set({ [key]: e.target.value })}>
          {c.partsOfDay.map(([value, text]) => <option key={value} value={value}>{text}</option>)}
        </select>
      )}
    </Field>
  )

  return (
    <form onSubmit={submit} noValidate className="space-y-10">
      <p className="text-muted">{c.lead(city.name)}</p>
      {!!existing?.plans.length && <Notice>{c.editWarning}</Notice>}
      <fieldset>
        <legend className="mb-4 font-display text-2xl text-bay-900">{c.whereWhen}</legend>
        <div className="grid gap-5 sm:grid-cols-2">
          <div className="sm:col-span-2">
            <Field label={c.origin}>
              {(p) => (
                <select {...p} className="input" value={v.origin} onChange={(e) => set({ origin: e.target.value })}>
                  {city.origins.map((o) => <option key={o}>{o}</option>)}
                </select>
              )}
            </Field>
          </div>
          <Field label={c.departDate}>
            {(p) => (
              <input {...p} type="date" className="input" required value={v.depart_date} min={city.today}
                onChange={(e) => {
                  const d = e.target.value
                  if (d) set({ depart_date: d, return_date: d > v.return_date ? addDays(d, 2) : v.return_date })
                }} />
            )}
          </Field>
          {time(c.departTime, 'depart_time')}
          <Field label={c.returnDate(city.name)} error={shown.returns}>
            {(p) => (
              <input {...p} type="date" className="input" required value={v.return_date} min={v.depart_date}
                max={addDays(v.depart_date, meta.max_trip_days - 1)} onChange={(e) => e.target.value && set({ return_date: e.target.value })} />
            )}
          </Field>
          {time(c.returnTime(city.name), 'return_time')}
        </div>
      </fieldset>

      <fieldset>
        <legend className="mb-4 font-display text-2xl text-bay-900">{c.who}</legend>
        <div className="grid gap-5 sm:grid-cols-2">
          <Field label={c.group}>
            {(p) => (
              <select {...p} className="input" value={v.group_size} onChange={(e) => set({ group_size: Number(e.target.value) })}>
                {Array.from({ length: meta.max_group_size }, (_, i) => <option key={i} value={i + 1}>{i + 1}</option>)}
              </select>
            )}
          </Field>
          <Field label={c.tier}>
            {(p) => (
              <select {...p} className="input" value={v.hotel_tier} onChange={(e) => set({ hotel_tier: e.target.value as TripIn['hotel_tier'] })}>
                {c.tiers.map(([value, text]) => <option key={value} value={value}>{text}</option>)}
              </select>
            )}
          </Field>
          <div className="sm:col-span-2">
            <Field label={c.budget} hint={c.budgetHint} error={shown.budget}>
              {(p) => (
                <input {...p} inputMode="numeric" className="input text-xl font-semibold" value={v.budget || ''} autoComplete="off"
                  onChange={(e) => set({ budget: Number(e.target.value.replace(/\D/g, '').slice(0, 8)) })} />
              )}
            </Field>
          </div>
        </div>
      </fieldset>

      <fieldset aria-describedby="interests-hint">
        <legend className="font-display text-2xl text-bay-900">{c.interests}</legend>
        <p id="interests-hint" className={shown.interests ? 'mt-1 font-semibold text-clay-dark' : 'mt-1 text-muted'}>
          {shown.interests ?? c.interestsHint}
        </p>
        <div className="mt-3 grid grid-cols-2 gap-3 sm:grid-cols-3">
          {city.interests.map((i, n) => (
            <label key={i.slug} className="panel flex min-h-12 cursor-pointer items-center gap-3 px-4 py-2 font-semibold has-checked:border-bay-700 has-checked:bg-bay-100">
              <input type="checkbox" className="size-5 accent-bay-700" checked={v.interests.includes(i.slug)}
                aria-invalid={shown.interests && n === 0 ? true : undefined} onChange={() => toggle(i.slug)} />
              {i.label}
            </label>
          ))}
        </div>
      </fieldset>

      {choices.length > 0 && (
        <fieldset aria-describedby="must-hint">
          <legend className="font-display text-2xl text-bay-900">{c.mustSee}</legend>
          <p id="must-hint" className="mt-1 text-muted">{c.mustSeeHint}</p>
          <div className="mt-3 grid gap-x-6 sm:grid-cols-2">
            {choices.map((p) => (
              <label key={p.id} className="flex min-h-11 cursor-pointer items-center gap-3">
                <input type="checkbox" className="size-5 shrink-0 accent-bay-700" checked={must.includes(p.id)}
                  disabled={!must.includes(p.id) && must.length >= 5}
                  onChange={() => set({ must_see_poi_ids: must.includes(p.id) ? must.filter((x) => x !== p.id) : [...must, p.id] })} />
                {p.name}
              </label>
            ))}
          </div>
        </fieldset>
      )}

      <fieldset>
        <legend className="mb-3 font-display text-2xl text-bay-900">{c.pace}</legend>
        <div className="grid gap-3 sm:grid-cols-3">
          {c.paces.map(([value, title, text]) => (
            <label key={value} className="panel flex cursor-pointer gap-3 px-4 py-3 has-checked:border-bay-700 has-checked:bg-bay-100">
              <input type="radio" name="pace" className="mt-1 size-5 shrink-0 accent-bay-700" checked={pace === value}
                onChange={() => set({ preferences: PACES[value as Pace] })} />
              <span>
                <span className="block font-semibold">{title}</span>
                <span className="block text-base text-muted">{text}</span>
              </span>
            </label>
          ))}
        </div>
      </fieldset>

      <FormError error={save.error} />
      <button className="btn-primary w-full px-8 text-lg sm:w-auto" disabled={save.isPending}>
        {save.isPending ? c.submitting : c.submit}
      </button>
    </form>
  )
}
