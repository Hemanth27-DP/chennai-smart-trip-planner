import { useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { api } from '../api/client'
import { CitySelect } from '../components/Journey'
import { PageHead } from '../components/PageHead'
import { PlacePhoto } from '../components/Photo'
import { Credit, ErrorState, Loading } from '../components/ui'
import { copy } from '../copy'

const HERO = {
  author: 'SlowPhoton', author_url: 'https://commons.wikimedia.org/wiki/File:Chennai_-_bird%27s-eye_view.jpg',
  source: 'Wikimedia Commons', licence: 'CC BY-SA 4.0', licence_url: 'https://creativecommons.org/licenses/by-sa/4.0',
}

export function Credits() {
  const c = copy.credits
  const meta = useQuery({ queryKey: ['meta'], queryFn: api.meta })
  const [chosen, setChosen] = useState('')
  const city = chosen || meta.data?.cities[0].slug
  const places = useQuery({ queryKey: ['places', city], queryFn: () => api.places(city!), enabled: !!city })
  const error = meta.error ?? places.error
  return (
    <>
      <PageHead title={c.title}><p className="max-w-2xl">{c.lead}</p></PageHead>
      <div className="page">
        {meta.data && <div className="mb-8 max-w-xs"><CitySelect cities={meta.data.cities} value={city!} label={copy.places.city} onChange={setChosen} /></div>}
        {error ? (
          <ErrorState error={error} retry={() => void (meta.error ? meta.refetch() : places.refetch())} />
        ) : !places.data ? (
          <Loading />
        ) : (
          <ul className="grid gap-x-8 gap-y-5 sm:grid-cols-2 lg:grid-cols-3">
            <li className="flex gap-4">
              <img src="/hero-small.webp" alt="" loading="lazy" className="size-20 shrink-0 rounded-lg object-cover" />
              <div><p className="font-semibold">{copy.landing.heroCredit}</p><Credit photo={HERO} /></div>
            </li>
            {places.data.map((p) => p.photo && (
              <li key={p.id} className="flex gap-4">
                <PlacePhoto place={p} className="size-20 shrink-0 rounded-lg" />
                <div><p className="font-semibold">{p.name}</p><Credit photo={p.photo} /></div>
              </li>
            ))}
          </ul>
        )}
      </div>
    </>
  )
}
