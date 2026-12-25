import { useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { useLocation, useNavigate, useSearchParams } from 'react-router'
import { api, type City, type Place } from '../api/client'
import { useSession } from '../auth'
import { CitySelect } from '../components/Journey'
import { GuideDialog } from '../components/GuideDialog'
import { PageHead } from '../components/PageHead'
import { PickBar, PlaceCard } from '../components/PlaceCard'
import { ErrorState, Field, Loading } from '../components/ui'
import { copy } from '../copy'

const c = copy.places

export function PlacesPage() {
  const { key } = useLocation() // following a link to this page starts again from its address
  const meta = useQuery({ queryKey: ['meta'], queryFn: api.meta })
  const wanted = useSearchParams()[0].get('city')
  const city = meta.data?.cities.find((x) => x.slug === wanted) ?? meta.data?.cities[0]
  const places = useQuery({ queryKey: ['places', city?.slug], queryFn: () => api.places(city!.slug), enabled: !!city })
  const error = meta.error ?? places.error
  return (
    <>
      <PageHead title={c.title(city?.name ?? '')}><p>{c.lead}</p></PageHead>
      <div className="page">
        {error ? (
          <ErrorState error={error} retry={() => void (meta.error ? meta.refetch() : places.refetch())} />
        ) : city && places.data ? (
          <Browse key={key} cities={meta.data!.cities} city={city} places={places.data} />
        ) : (
          <Loading rows={4} />
        )}
      </div>
      {city && <PickBar city={city.slug} />}
    </>
  )
}

function Browse({ cities, city, places }: { cities: City[]; city: City; places: Place[] }) {
  const navigate = useNavigate()
  const { pathname, search } = useLocation()
  const [filters, setFilters] = useState(search)
  const params = new URLSearchParams(filters)
  /** Mirror the filters in the address, so a filtered list can be linked to and survives going back.
   *  Written past the router on purpose: its updates arrive too late for fast typing. */
  const apply = (next: URLSearchParams) => {
    setFilters(next.toString())
    window.history.replaceState(window.history.state, '', next.size ? `${pathname}?${next}` : pathname)
  }
  const [guide, setGuide] = useState<Place | null>(null)
  const session = useSession()
  const get = (key: string) => params.get(key) ?? ''
  const set = (key: string, value: string) => {
    const next = new URLSearchParams(params)
    if (value) next.set(key, value)
    else next.delete(key)
    apply(next)
  }

  const type = city.interests.some((i) => i.slug === get('type')) ? get('type') : ''
  const words = get('q').trim().toLowerCase()
  const byName = places.filter((p) =>
    (!words || p.name.toLowerCase().includes(words)) && (!get('area') || p.area === get('area')) && (!get('free') || !p.entry_fee))
  const groups = city.interests
    .filter((i) => !type || i.slug === type)
    .map((i) => ({ ...i, places: byName.filter((p) => p.category === i.slug).sort((a, b) => a.id - b.id) }))
    .filter((g) => g.places.length)
  const found = groups.reduce((n, g) => n + g.places.length, 0)
  return (
    <>
      <div className="panel p-4 sm:p-6">
        <div className="grid gap-4 sm:grid-cols-2 sm:items-end lg:grid-cols-[14rem_1fr_16rem_auto]">
          <CitySelect cities={cities} value={city.slug} label={c.city} onChange={(slug) => void navigate(`/places?city=${slug}`)} />
          <Field label={c.search}>
            {(p) => <input {...p} type="search" className="input" autoComplete="off" value={get('q')} onChange={(e) => set('q', e.target.value)} />}
          </Field>
          <Field label={c.area}>
            {(p) => (
              <select {...p} className="input" value={get('area')} onChange={(e) => set('area', e.target.value)}>
                <option value="">{c.anyArea}</option>
                {[...new Set(places.map((x) => x.area))].sort().map((a) => <option key={a}>{a}</option>)}
              </select>
            )}
          </Field>
          <label className="flex min-h-12 cursor-pointer items-center gap-3 font-semibold">
            <input type="checkbox" className="size-5 accent-bay-700" checked={!!get('free')} onChange={(e) => set('free', e.target.checked ? '1' : '')} />
            {c.freeOnly}
          </label>
        </div>
        <fieldset className="mt-5">
          <legend className="mb-2 font-semibold">{c.type}</legend>
          <div className="flex flex-wrap gap-2">
            {[{ slug: '', label: c.all }, ...city.interests].map((i) => (
              <label key={i.slug} className="chip has-checked:border-bay-900 has-checked:bg-bay-900 has-checked:text-white has-focus-visible:outline-3 has-focus-visible:outline-offset-2 has-focus-visible:outline-saffron">
                <input type="radio" name="type" className="sr-only" checked={type === i.slug} onChange={() => set('type', i.slug)} />
                {i.label} <span className="font-normal">{byName.filter((p) => !i.slug || p.category === i.slug).length}</span>
              </label>
            ))}
          </div>
        </fieldset>
      </div>
      <p role="status" className={found ? 'sr-only' : 'mt-8 text-lg'}>{found ? c.found(found) : c.none}</p>
      {!found && <button type="button" className="btn-quiet mt-4" onClick={() => apply(new URLSearchParams({ city: city.slug }))}>{c.clear}</button>}
      {groups.map((g) => (
        <section key={g.slug} className="mt-10" aria-labelledby={`type-${g.slug}`}>
          <h2 id={`type-${g.slug}`}>{g.label} <span className="ml-1 font-sans text-lg text-muted">{c.found(g.places.length)}</span></h2>
          <ul className="mt-4 grid grid-cols-2 gap-3 sm:gap-5 lg:grid-cols-4">
            {g.places.map((p) => <PlaceCard key={p.id} place={p} city={city} onGuide={session ? () => setGuide(p) : undefined} />)}
          </ul>
        </section>
      ))}
      <p className="mt-10 text-muted">{copy.plan.unverified}</p>
      {guide && <GuideDialog place={guide} onClose={() => setGuide(null)} />}
    </>
  )
}
