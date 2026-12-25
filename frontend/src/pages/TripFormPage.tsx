import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { type FormEvent, type ReactNode, useState } from 'react'
import { useNavigate, useParams, useSearchParams } from 'react-router'
import { api, type City, mediaUrl, type Meta, type TripDetail, type TripIn } from '../api/client'
import { Icon, type IconName } from '../components/Icon'
import { PageHead } from '../components/PageHead'
import { PlacePhoto } from '../components/Photo'
import { ErrorState, Field, FormError, Loading, Notice } from '../components/ui'
import { copy } from '../copy'
import { clearPicks } from '../picks'
import { addDays, daysBetween, formatDay, money } from '../format'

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
    <>
      <PageHead title={id ? copy.form.editTitle : copy.form.title}>
        {meta.data && <p>{copy.form.lead(meta.data.cities[0].name)}</p>}
      </PageHead>
      <div className="page">
        {failed ? (
          <ErrorState error={failed} retry={() => void (meta.error ? meta.refetch() : trip.refetch())} />
        ) : meta.data && (!id || trip.data) ? (
          <TripForm meta={meta.data} existing={trip.data} />
        ) : (
          <Loading rows={4} />
        )}
      </div>
    </>
  )
}

function initial(meta: Meta, city: City, q: URLSearchParams, t?: TripDetail): TripIn {
  if (t)
    return {
      city: t.city, origin: t.origin, depart_date: t.depart_date, depart_time: t.depart_time, return_date: t.return_date,
      return_time: t.return_time, group_size: t.group_size, budget: t.budget, interests: t.interests,
      must_see_poi_ids: t.must_see_poi_ids, hotel_tier: t.hotel_tier, preferences: t.preferences,
    }
  // Details picked on the start page. Anything that isn't usable falls back to the default.
  const list = (key: string) => (q.get(key) ?? '').split(',').filter(Boolean)
  const date = (key: string) => (/^\d{4}-\d\d-\d\d$/.test(q.get(key) ?? '') ? q.get(key)! : '')
  const depart = date('depart') >= city.today ? date('depart') : addDays(city.today, 10)
  const nights = date('return') ? daysBetween(depart, date('return')) : -1
  const group = Number(q.get('group'))
  return {
    city: city.slug, origin: city.origins.find((o) => o === q.get('origin')) ?? city.origins[0], depart_date: depart, depart_time: '08:00',
    return_date: nights >= 0 && nights < meta.max_trip_days ? date('return') : addDays(depart, 2), return_time: '21:00',
    group_size: Number.isInteger(group) && group >= 1 && group <= meta.max_group_size ? group : 2,
    budget: Number((q.get('budget') ?? '').replace(/\D/g, '').slice(0, 8)),
    interests: city.interests.map((i) => i.slug).filter((s) => list('interests').includes(s)),
    must_see_poi_ids: list('see').map(Number).filter(Number.isInteger).slice(0, 5), hotel_tier: 'any', preferences: PACES.balanced,
  }
}

function TripForm({ meta, existing }: { meta: Meta; existing?: TripDetail }) {
  const c = copy.form
  const navigate = useNavigate()
  const qc = useQueryClient()
  const [params] = useSearchParams()
  const [v, setV] = useState(() => initial(meta, meta.cities[0], params, existing))
  const [tried, setTried] = useState(false)
  const city = meta.cities.find((x) => x.slug === v.city) ?? meta.cities[0]
  const places = useQuery({ queryKey: ['places', v.city], queryFn: () => api.places(v.city!) })
  const set = (patch: Partial<TripIn>) => setV((old) => ({ ...old, ...patch }))
  const save = useMutation({
    mutationFn: (t: TripIn) => (existing ? api.updateTrip(existing.id, t) : api.createTrip(t)),
    onSuccess: (t) => {
      if (!existing) clearPicks()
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
  const cover = (slug: string) => {
    const url = places.data?.filter((p) => p.category === slug && p.photo).sort((a, b) => a.id - b.id)[0]?.photo?.thumb_url // best known first
    return url ? mediaUrl(url) : undefined
  }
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
    <form onSubmit={submit} noValidate className="grid items-start gap-6 lg:grid-cols-[1fr_20rem] lg:gap-8">
      <div className="min-w-0 space-y-6">
        {!!existing?.plans.length && <Notice>{c.editWarning}</Notice>}
        <fieldset className="panel p-5 sm:p-7">
          <legend className="float-left w-full mb-4 font-display text-2xl text-bay-900">{c.whereWhen}</legend>
          <div className="clear-both grid gap-5 sm:grid-cols-2">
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

        <fieldset className="panel p-5 sm:p-7">
          <legend className="float-left w-full mb-4 font-display text-2xl text-bay-900">{c.who}</legend>
          <div className="clear-both grid gap-5 sm:grid-cols-2">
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

        <fieldset className="panel p-5 sm:p-7" aria-describedby="interests-hint">
          <legend className="float-left w-full font-display text-2xl text-bay-900">{c.interests}</legend>
          <p id="interests-hint" className={shown.interests ? 'clear-both pt-1 font-semibold text-clay-dark' : 'clear-both pt-1 text-muted'}>
            {shown.interests ?? c.interestsHint}
          </p>
          <div className="mt-3 grid grid-cols-2 gap-3 sm:grid-cols-3">
            {city.interests.map((i, n) => (
              <label key={i.slug} className="panel cursor-pointer overflow-hidden font-semibold hover:border-bay-700 has-checked:border-bay-700 has-checked:bg-bay-100 has-checked:ring-2 has-checked:ring-bay-700">
                {cover(i.slug) && <img src={cover(i.slug)} alt="" loading="lazy" className="aspect-5/3 w-full object-cover" />}
                <span className="flex min-h-12 items-center gap-3 px-3 py-2 sm:px-4">
                <input type="checkbox" className="size-5 accent-bay-700" checked={v.interests.includes(i.slug)}
                  aria-invalid={shown.interests && n === 0 ? true : undefined} onChange={() => toggle(i.slug)} />
                {i.label}
                </span>
              </label>
            ))}
          </div>
        </fieldset>

        {choices.length > 0 && (
          <fieldset className="panel p-5 sm:p-7" aria-describedby="must-hint">
            <legend className="float-left w-full font-display text-2xl text-bay-900">{c.mustSee}</legend>
            <p id="must-hint" className="clear-both pt-1 text-muted">{c.mustSeeHint}</p>
            {city.interests.filter((i) => v.interests.includes(i.slug)).map((i) => (
              <div key={i.slug} role="group" aria-label={i.label} className="mt-5">
                <h3>{i.label}</h3>
            <div className="mt-2 grid gap-3 sm:grid-cols-2">
                  {choices.filter((p) => p.category === i.slug).map((p) => (
                    <label key={p.id} className="flex min-h-16 cursor-pointer items-center gap-3 rounded-xl border border-line p-2 pr-3 hover:border-bay-700 has-checked:border-bay-700 has-checked:bg-bay-100 has-disabled:cursor-not-allowed has-disabled:opacity-70">
                      <PlacePhoto place={p} className="h-14 w-18 shrink-0 rounded-lg" />
                      <span className="grow leading-snug font-semibold" id={`see-${p.id}`}>{p.name}</span>
                      <input type="checkbox" aria-labelledby={`see-${p.id}`} className="size-5 shrink-0 accent-bay-700" checked={must.includes(p.id)}
                        disabled={!must.includes(p.id) && must.length >= 5}
                        onChange={() => set({ must_see_poi_ids: must.includes(p.id) ? must.filter((x) => x !== p.id) : [...must, p.id] })} />
                    </label>
                  ))}
                </div>
              </div>
            ))}
          </fieldset>
        )}

        <fieldset className="panel p-5 sm:p-7">
          <legend className="float-left w-full mb-3 font-display text-2xl text-bay-900">{c.pace}</legend>
          <div className="clear-both grid gap-3 sm:grid-cols-3">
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

      </div>
      <aside className="panel overflow-hidden lg:sticky lg:top-6" aria-labelledby="summary">
        <div className="space-y-3 p-5 sm:p-6">
          <h2 id="summary" className="text-2xl!">{c.summary}</h2>
          <ul className="space-y-2">
            <Fact icon="pin">{c.route(v.origin, city.name)}</Fact>
            <Fact icon="calendar">{formatDay(v.depart_date)} – {formatDay(v.return_date)}, {c.nights(Math.max(0, daysBetween(v.depart_date, v.return_date)))}</Fact>
            <Fact icon="people">{copy.people(v.group_size)}</Fact>
            <Fact icon="rupee">
              {v.budget ? <><strong>{money(v.budget)}</strong><span className="block text-base text-muted">{c.each(money(v.budget / v.group_size))}</span></> : c.noBudget}
            </Fact>
          </ul>
          <FormError error={save.error} />
          <button className="btn-primary w-full text-lg" disabled={save.isPending}>
            {save.isPending ? c.submitting : c.submit}
          </button>
        </div>
      </aside>
    </form>
  )
}

function Fact({ icon, children }: { icon: IconName; children: ReactNode }) {
  return <li className="flex gap-3"><Icon name={icon} className="mt-1 size-5 text-clay" /><span>{children}</span></li>
}
