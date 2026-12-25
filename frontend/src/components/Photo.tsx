import { mediaUrl, type Place } from '../api/client'
import { copy } from '../copy'
import { Kolam } from './Kolam'

/** A place's cover photo. Credits are on the photo credits page and in the place guide. */
export function PlacePhoto({ place, className = '', large, alt }: { place: Place; className?: string; large?: boolean; alt?: string }) {
  const p = place.photo
  if (!p)
    return (
      <div className={`grid place-items-center overflow-hidden bg-bay-800 text-saffron ${className}`}>
        <Kolam size={5} className="h-4/5 max-h-40" />
        <span className="sr-only">{copy.place.noPhoto}</span>
      </div>
    )
  return <img src={mediaUrl((!large && p.thumb_url) || p.url)} alt={alt ?? p.caption ?? place.name} loading="lazy" decoding="async" className={`bg-bay-100 object-cover ${className}`} />
}

/** Up to `max` photos side by side; the first one is wider. */
export function PhotoStrip({ places, max = 3, className = '' }: { places: Place[]; max?: number; className?: string }) {
  const shown = places.filter((p) => p.photo).slice(0, max)
  if (!shown.length)
    return <div className={`grid place-items-center overflow-hidden bg-bay-800 text-saffron ${className}`}><Kolam size={5} className="h-4/5 max-h-40" /></div>
  return (
    <div className={`flex gap-1 overflow-hidden bg-white ${className}`}>
      {shown.map((p, i) => (
        <PlacePhoto key={p.id} place={p} large={i === 0} className={`h-full min-w-0 basis-0 ${i === 0 ? 'grow-2' : 'grow'}`} />
      ))}
    </div>
  )
}
