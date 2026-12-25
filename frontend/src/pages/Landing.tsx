import { useQuery } from '@tanstack/react-query'
import { type FormEvent, useState } from 'react'
import { Link, useNavigate, useSearchParams } from 'react-router'
import { api, type City, mediaUrl, type Meta, type Place } from '../api/client'
import { ClipReel } from '../components/Clip'
import { DateRange } from '../components/DateRange'
import { Icon } from '../components/Icon'
import { CitySelect, OriginSelect } from '../components/Journey'
import { PlacePhoto } from '../components/Photo'
import { PickBar, PlaceCard } from '../components/PlaceCard'
import { PriceCheck } from '../components/PriceCheck'
import { Field } from '../components/ui'
import { copy } from '../copy'
import { originFor } from '../details'
import { addDays } from '../format'
import { planUrl, usePicks } from '../picks'
import { useQuote } from '../quote'

const FIRST = 8
/** Columns that leave no single card on a row of its own. */
const COLUMNS: Record<number, string> = { 3: 'lg:grid-cols-3', 4: 'lg:grid-cols-4', 5: 'lg:grid-cols-5', 7: 'lg:grid-cols-7', 8: 'lg:grid-cols-4', 9: 'lg:grid-cols-5', 10: 'lg:grid-cols-5' }

export function Landing() {
  const c = copy.landing
  const meta = useQuery({ queryKey: ['meta'], queryFn: api.meta })
  const [params, setParams] = useSearchParams()
  const city = meta.data?.cities.find((x) => x.slug === params.get('city')) ?? meta.data?.cities[0]
  const picks = usePicks(city?.slug ?? '')
  const choose = (slug: string) => setParams({ city: slug }, { replace: true, preventScrollReset: true })
  const other = city && city !== meta.data?.cities[0] ? city.photo_url : null // the first city has its own wide photo
  return (
    <>
      <section className="relative isolate bg-bay-900 text-white">
        {other ? <img src={mediaUrl(other)} alt="" className="absolute inset-0 -z-20 size-full object-cover" /> : (
          <picture>
            <source media="(max-width: 640px)" srcSet="/hero-small.webp" />
            <img src="/hero.webp" alt="" fetchPriority="high" className="absolute inset-0 -z-20 size-full object-cover object-[50%_35%]" />
          </picture>
        )}
        <div className="absolute inset-0 -z-10 bg-linear-to-b from-bay-900/85 via-bay-900/60 to-bay-900/40 sm:bg-linear-to-r sm:from-bay-900/90 sm:via-bay-900/65 sm:to-bay-900/10" />
        <div className="mx-auto max-w-6xl px-4 pt-8 pb-8 sm:px-6 sm:pt-12 sm:pb-12">
          <p className="w-fit rounded-full bg-saffron px-3 py-0.5 text-base font-semibold text-bay-900">{c.tag}</p>
          <h1 className="mt-4 max-w-3xl text-4xl text-white sm:text-6xl">{c.title}</h1>
          <p className="mt-4 max-w-2xl text-lg leading-relaxed text-white">{c.lead}</p>
          <a href="#how" className="mt-1 inline-flex min-h-11 items-center font-semibold text-white underline decoration-saffron decoration-2 underline-offset-4">{c.seeHow}</a>
          <div className="mt-5">
            {meta.data && city ? (
              <Search meta={meta.data} city={city} picks={picks} choose={choose} />
            ) : meta.error ? (
              <Link to="/plan" className="btn-primary px-8 text-lg">{c.cta}</Link>
            ) : (
              <div role="status" className="h-44 animate-pulse rounded-2xl bg-white/85 lg:h-36"><span className="sr-only">{copy.loading}</span></div>
            )}
          </div>
        </div>
      </section>
      <section id="how" className="bg-white">
        <div className="page">
          <h2>{c.stepsTitle}</h2>
          <ol className="mt-8 grid gap-x-8 gap-y-8 sm:grid-cols-2 lg:grid-cols-4">
            {c.steps.map(([title, text], i) => (
              <li key={title}>
                <span className="grid size-12 place-items-center rounded-full bg-saffron-100 text-clay-dark">
                  <Icon name={(['calendar', 'rupee', 'swap', 'check'] as const)[i]} className="size-6" />
                </span>
                <h3 className="mt-3">{title}</h3>
                <p className="mt-1 text-muted">{text}</p>
              </li>
            ))}
          </ol>
        </div>
      </section>
      {meta.data && city && <Cities cities={meta.data.cities} city={city} choose={choose} />}
      {city && <Places key={city.slug} city={city} />}
      <section className="bg-bay-900 text-bay-100">
        <div className="page grid gap-x-14 gap-y-10 lg:grid-cols-[1.3fr_1fr]">
          <div>
            <h2 className="text-white">{c.featuresTitle}</h2>
            <dl className="mt-6 divide-y divide-bay-700">
              {c.features.map(([title, text]) => (
                <div key={title} className="py-4 first:pt-0">
                  <dt className="text-lg font-bold text-white">{title}</dt>
                  <dd className="mt-0.5">{text}</dd>
                </div>
              ))}
            </dl>
          </div>
          <div className="h-fit rounded-2xl bg-white p-6 text-ink sm:p-8">
            <h2 className="text-2xl!">{c.engineTitle}</h2>
            <p className="mt-3">{c.engine}</p>
            <Link to="/method" className="btn-text mt-2">{c.engineLink}</Link>
          </div>
        </div>
      </section>
      <section className="bg-white">
        <div className="page">
          <div className="rounded-2xl bg-saffron-100 p-6 sm:p-8">
            <h3>{c.honestTitle}</h3>
            <p className="mt-1 max-w-3xl">{c.honest}</p>
          </div>
        </div>
      </section>
      {city && <PickBar city={city.slug} />}
    </>
  )
}

function Search({ meta, city, picks, choose }: { meta: Meta; city: City; picks: Place[]; choose: (slug: string) => void }) {
  const c = copy.landing.search
  const navigate = useNavigate()
  const [from, setFrom] = useState('')
  const [dates, setDates] = useState({ start: addDays(city.today, 10), end: addDays(city.today, 12) })
  const [group, setGroup] = useState(2)
  const [budget, setBudget] = useState(0)
  const origin = originFor(city, from)
  const quote = useQuote({ city: city.slug, origin, depart_date: dates.start, return_date: dates.end, depart_time: '08:00', return_time: '21:00', group_size: group })
  const submit = (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault()
    void navigate(planUrl({
      city: city.slug, origin, depart: dates.start, return: dates.end, group: String(group), budget: budget ? String(budget) : '',
    }, picks))
  }
  return (
    <form onSubmit={submit} aria-label={c.label} className="rounded-2xl bg-white p-4 text-ink shadow-xl shadow-bay-900/25 sm:p-5">
      <div className="grid grid-cols-2 items-end gap-3 lg:grid-cols-[1fr_1fr_1.9fr_0.6fr_0.9fr_auto]">
        <OriginSelect city={city} value={origin} onChange={setFrom} />
        <CitySelect cities={meta.cities} value={city.slug} onChange={choose} />
        <DateRange className="col-span-2 lg:col-span-1" value={dates} today={city.today} maxDays={meta.max_trip_days} onChange={setDates} />
        <Field label={c.group}>
          {(p) => (
            <select {...p} name="group" className="input" value={group} onChange={(e) => setGroup(Number(e.target.value))}>
              {Array.from({ length: meta.max_group_size }, (_, i) => <option key={i} value={i + 1}>{i + 1}</option>)}
            </select>
          )}
        </Field>
        <Field label={c.budget}>
          {(p) => (
            <input {...p} name="budget" inputMode="numeric" autoComplete="off" className="input font-semibold" value={budget || ''}
              onChange={(e) => setBudget(Number(e.target.value.replace(/\D/g, '').slice(0, 8)))} />
          )}
        </Field>
        <button className="btn-primary min-h-12 px-6 max-lg:col-span-2">{c.submit}</button>
      </div>
      <div className="mt-3 border-t border-line pt-3"><PriceCheck compact quote={quote} budget={budget} group={group} onUse={setBudget} /></div>
    </form>
  )
}

function Cities({ cities, city, choose }: { cities: City[]; city: City; choose: (slug: string) => void }) {
  const c = copy.landing
  return (
    <section className="bg-white" aria-labelledby="cities">
      <div className="page">
        <h2 id="cities">{c.citiesTitle}</h2>
        <p className="mt-2 text-lg text-muted">{c.citiesLead}</p>
        <ul className="mt-6 grid grid-cols-2 gap-3 sm:grid-cols-3 sm:gap-5 lg:grid-cols-5">
          {cities.map((x) => (
            <li key={x.slug}>
              <button type="button" aria-pressed={x === city} onClick={() => choose(x.slug)}
                className={`group relative block size-full overflow-hidden rounded-2xl bg-bay-900 text-left text-white ${x === city ? 'ring-4 ring-saffron' : ''}`}>
                {x.photo_url && <img src={mediaUrl(x.photo_url.replace(/\.webp$/, '-small.webp'))} alt="" loading="lazy" className="aspect-4/5 size-full object-cover transition-transform duration-300 group-hover:scale-105" />}
                <span className="absolute inset-x-0 bottom-0 bg-linear-to-t from-bay-900 via-bay-900/90 to-transparent px-4 pt-16 pb-3">
                  <span className="block text-xl leading-tight font-bold">{x.name}</span>
                  <span className="block text-base leading-snug">{x.tagline}</span>
                </span>
                {x === city && <span className="absolute top-3 left-3 rounded-full bg-saffron px-3 py-0.5 font-semibold text-bay-900">{c.chosen}</span>}
              </button>
            </li>
          ))}
        </ul>
      </div>
    </section>
  )
}

function Places({ city }: { city: City }) {
  const c = copy.landing
  const places = useQuery({ queryKey: ['places', city.slug], queryFn: () => api.places(city.slug) })
  if (!places.data) return null
  // The city file lists places best known first. Take one of each kind in turn, so the short list shows the range.
  const byId = [...places.data].sort((a, b) => Number(!a.photo) - Number(!b.photo) || a.id - b.id)
  const turn = (p: Place) => byId.filter((x) => x.category === p.category).indexOf(p)
  const kinds = city.interests.map((i) => ({ ...i, places: byId.filter((p) => p.category === i.slug) })).filter((i) => i.places.length)
  const clips = byId.filter((p) => p.clip).slice(0, 4)
  return (
    <div className="page">
      <section aria-labelledby="types">
        <h2 id="types">{c.typesTitle(city.name)}</h2>
        <ul className={`mt-5 grid grid-cols-2 gap-3 sm:grid-cols-3 sm:gap-5 ${COLUMNS[kinds.length] ?? 'lg:grid-cols-6'}`}>
          {kinds.map((i) => (
            <li key={i.slug}>
              <Link to={`/places?city=${city.slug}&type=${i.slug}`} className="group relative block overflow-hidden rounded-2xl bg-bay-900 text-white">
                <PlacePhoto place={i.places[0]} alt="" className="aspect-4/5 w-full transition-transform duration-300 group-hover:scale-105 max-sm:aspect-4/3" />
                <span className="absolute inset-x-0 bottom-0 bg-linear-to-t from-bay-900 via-bay-900/85 to-transparent px-4 pt-14 pb-3">
                  <span className="block text-xl leading-tight font-bold">{i.label}</span>
                  <span className="block text-base">{copy.places.found(i.places.length)}</span>
                </span>
              </Link>
            </li>
          ))}
        </ul>
      </section>
      {clips.length > 0 && (
        <section className="mt-14" aria-labelledby="clips">
          <h2 id="clips">{c.clipsTitle(city.name)}</h2>
          <p className="mt-2 mb-6 text-lg text-muted">{c.clipsLead}</p>
          <ClipReel places={clips} />
        </section>
      )}
      <section className="mt-14" aria-labelledby="places">
        <h2 id="places">{c.placesTitle}</h2>
        <p className="mt-2 text-lg text-muted">{c.placesLead}</p>
        <ul className="mt-6 grid grid-cols-2 gap-3 sm:gap-5 lg:grid-cols-4">
          {[...byId].sort((a, b) => turn(a) - turn(b)).slice(0, FIRST).map((p) => <PlaceCard key={p.id} place={p} city={city} />)}
        </ul>
        <Link className="btn-quiet mt-8" to={`/places?city=${city.slug}`}>{c.showAll(places.data.length, city.name)}</Link>
      </section>
    </div>
  )
}
