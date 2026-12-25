import { useQuery } from '@tanstack/react-query'
import { type FormEvent, useState } from 'react'
import { Link, useNavigate } from 'react-router'
import { api, type City, type Meta, type Place } from '../api/client'
import { Icon } from '../components/Icon'
import { PlacePhoto } from '../components/Photo'
import { Field } from '../components/ui'
import { copy } from '../copy'
import { addDays, money } from '../format'

const MAX_PICKS = 5
const FIRST = 8

/** Trip details travel to the form in the address, so they survive logging in. */
function planUrl(details: Record<string, string>, picks: Place[]) {
  const q = new URLSearchParams(Object.entries(details).filter(([, v]) => v))
  if (picks.length) {
    q.set('see', picks.map((p) => p.id).join(','))
    q.set('interests', [...new Set(picks.map((p) => p.category))].join(','))
  }
  return `/plan${q.size ? `?${q}` : ''}`
}

export function Landing() {
  const c = copy.landing
  const [picks, setPicks] = useState<Place[]>([])
  const meta = useQuery({ queryKey: ['meta'], queryFn: api.meta })
  const city = meta.data?.cities[0]
  return (
    <>
      <section className="relative isolate bg-bay-900 text-white">
        <picture>
          <source media="(max-width: 640px)" srcSet="/hero-small.webp" />
          <img src="/hero.webp" alt="" fetchPriority="high" className="absolute inset-0 -z-20 size-full object-cover object-[50%_35%]" />
        </picture>
        <div className="absolute inset-0 -z-10 bg-linear-to-b from-bay-900/85 via-bay-900/60 to-bay-900/40 sm:bg-linear-to-r sm:from-bay-900/90 sm:via-bay-900/65 sm:to-bay-900/10" />
        <div className="mx-auto max-w-6xl px-4 pt-14 pb-10 sm:px-6 sm:pt-24 sm:pb-14">
          <h1 className="max-w-2xl text-5xl text-white sm:text-7xl">{c.title}</h1>
          <p className="mt-5 max-w-xl text-xl leading-relaxed text-white">{c.lead}</p>
          <div className="mt-10 sm:mt-14">
            {meta.data && city ? (
              <Search meta={meta.data} city={city} picks={picks} />
            ) : meta.error ? (
              <Link to="/plan" className="btn-primary px-8 text-lg">{c.cta}</Link>
            ) : (
              <div role="status" className="h-44 animate-pulse rounded-2xl bg-white/85 lg:h-32"><span className="sr-only">{copy.loading}</span></div>
            )}
          </div>
        </div>
      </section>
      {city && <Places city={city} picks={picks} setPicks={setPicks} />}
      <section className="bg-white">
        <div className="page">
          <h2>{c.stepsTitle}</h2>
          <ol className="mt-8 grid gap-x-8 gap-y-8 sm:grid-cols-2 lg:grid-cols-4">
            {c.steps.map(([title, text], i) => (
              <li key={title}>
                <span className="grid size-12 place-items-center rounded-full bg-saffron-100 text-clay-dark">
                  <Icon name={(['rupee', 'calendar', 'pin', 'check'] as const)[i]} className="size-6" />
                </span>
                <h3 className="mt-3">{title}</h3>
                <p className="mt-1 text-muted">{text}</p>
              </li>
            ))}
          </ol>
          <div className="mt-12 rounded-2xl bg-saffron-100 p-6 sm:p-8">
            <h3>{c.honestTitle}</h3>
            <p className="mt-1 max-w-3xl">{c.honest}</p>
          </div>
        </div>
      </section>
      {picks.length > 0 && (
        <div className="sticky bottom-0 z-10 border-t border-line bg-white">
          <div className="mx-auto flex max-w-6xl items-center justify-between gap-4 px-4 py-3 sm:px-6">
            <p role="status" className="font-semibold">{c.picked(picks.length)}</p>
            <Link to={planUrl({}, picks)} className="btn-primary">{c.planPicked}</Link>
          </div>
        </div>
      )}
    </>
  )
}

function Search({ meta, city, picks }: { meta: Meta; city: City; picks: Place[] }) {
  const c = copy.landing.search
  const navigate = useNavigate()
  const [depart, setDepart] = useState(addDays(city.today, 10))
  const [back, setBack] = useState(addDays(city.today, 12))
  const submit = (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault()
    const f = Object.fromEntries(new FormData(e.currentTarget)) as Record<string, string>
    void navigate(planUrl({ ...f, budget: f.budget.replace(/\D/g, '') }, picks))
  }
  return (
    <form onSubmit={submit} aria-label={c.label} className="rounded-2xl bg-white p-4 text-ink shadow-xl shadow-bay-900/25 sm:p-6">
      <div className="grid grid-cols-2 items-end gap-x-4 gap-y-4 lg:grid-cols-[1.1fr_1fr_1fr_0.7fr_1fr_auto]">
        <div className="col-span-2 sm:col-span-1">
          <Field label={c.origin}>
            {(p) => <select {...p} name="origin" className="input">{city.origins.map((o) => <option key={o}>{o}</option>)}</select>}
          </Field>
        </div>
        <Field label={c.depart}>
          {(p) => (
            <input {...p} name="depart" type="date" className="input" required min={city.today} value={depart}
              onChange={(e) => {
                const d = e.target.value
                setDepart(d)
                if (d && (d > back || back > addDays(d, meta.max_trip_days - 1))) setBack(addDays(d, 2))
              }} />
          )}
        </Field>
        <Field label={c.return(city.name)}>
          {(p) => (
            <input {...p} name="return" type="date" className="input" required min={depart || city.today}
              max={depart ? addDays(depart, meta.max_trip_days - 1) : undefined} value={back} onChange={(e) => setBack(e.target.value)} />
          )}
        </Field>
        <Field label={c.group}>
          {(p) => (
            <select {...p} name="group" className="input" defaultValue={2}>
              {Array.from({ length: meta.max_group_size }, (_, i) => <option key={i} value={i + 1}>{i + 1}</option>)}
            </select>
          )}
        </Field>
        <Field label={c.budget}>{(p) => <input {...p} name="budget" inputMode="numeric" autoComplete="off" maxLength={11} className="input" />}</Field>
        <button className="btn-primary col-span-2 min-h-12 px-7 text-lg sm:col-span-1">{c.submit}</button>
      </div>
    </form>
  )
}

function Places({ city, picks, setPicks }: { city: City; picks: Place[]; setPicks: (p: Place[]) => void }) {
  const c = copy.landing
  const [interest, setInterest] = useState('')
  const [all, setAll] = useState(false)
  const places = useQuery({ queryKey: ['places', city.slug], queryFn: () => api.places(city.slug) })
  if (!places.data) return null
  const label = (slug: string) => city.interests.find((i) => i.slug === slug)?.label ?? slug
  // The city file lists places best known first. Take one of each kind in turn, so the short list shows the range.
  const byId = [...places.data].sort((a, b) => Number(!a.photo) - Number(!b.photo) || a.id - b.id)
  const turn = (p: Place) => byId.filter((x) => x.category === p.category).indexOf(p)
  const list = byId.filter((p) => !interest || p.category === interest).sort((a, b) => turn(a) - turn(b))
  const shown = all || interest ? list : list.slice(0, FIRST)
  return (
    <section className="page" aria-labelledby="places">
      <h2 id="places">{c.placesTitle}</h2>
      <p className="mt-2 text-lg text-muted">{c.placesLead}</p>
      <fieldset className="mt-6">
        <legend className="sr-only">{c.filter}</legend>
        <div className="flex flex-wrap gap-2">
          {[{ slug: '', label: c.all }, ...city.interests].map((i) => (
            <label key={i.slug} className="chip has-checked:border-bay-900 has-checked:bg-bay-900 has-checked:text-white has-focus-visible:outline-3 has-focus-visible:outline-offset-2 has-focus-visible:outline-saffron">
              <input type="radio" name="kind" className="sr-only" checked={interest === i.slug} onChange={() => setInterest(i.slug)} />
              {i.label}
            </label>
          ))}
        </div>
      </fieldset>
      <ul className="mt-6 grid grid-cols-2 gap-3 sm:gap-5 lg:grid-cols-4">
        {shown.map((p) => {
          const on = picks.some((x) => x.id === p.id)
          return (
            <li key={p.id} className="panel flex flex-col overflow-hidden">
              <PlacePhoto place={p} className="aspect-4/3 w-full" />
              <div className="flex grow flex-col p-3 sm:p-4">
                <h3 className="text-base sm:text-lg">{p.name}</h3>
                <p className="mb-3 text-base text-muted">{label(p.category)}. {p.entry_fee ? copy.place.fee(money(p.entry_fee)) : copy.place.free}</p>
                <button type="button" aria-pressed={on} aria-label={c.addFor(p.name)} disabled={!on && picks.length >= MAX_PICKS}
                  className={`${on ? 'btn bg-bay-900 text-white' : 'btn-quiet'} mt-auto w-full px-3!`}
                  onClick={() => setPicks(on ? picks.filter((x) => x.id !== p.id) : [...picks, p])}>
                  <Icon name={on ? 'check' : 'plus'} /> {on ? c.added : c.add}
                </button>
              </div>
            </li>
          )
        })}
      </ul>
      {shown.length < list.length && (
        <button type="button" className="btn-quiet mt-8" onClick={() => setAll(true)}>{c.showAll(list.length)}</button>
      )}
    </section>
  )
}
