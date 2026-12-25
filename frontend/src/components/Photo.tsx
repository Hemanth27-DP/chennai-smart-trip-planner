import { mediaUrl, type Place } from '../api/client'
import { Icon, type IconName } from './Icon'
import { Kolam } from './Kolam'

/** Places we have no free photo of get a card in the colours of their type. */
const KIND: Record<string, IconName> = {
  temples: 'temple', heritage: 'temple', faith: 'temple', museums: 'museum', shopping: 'bag', beach: 'water', lakes: 'water', nature: 'leaf',
  wildlife: 'leaf', viewpoints: 'hill', family: 'people',
}
const CARD: Record<string, string> = {
  temples: 'from-clay to-clay-dark', heritage: 'from-clay to-clay-dark', faith: 'from-clay to-clay-dark', shopping: 'from-clay-dark to-bay-900',
  nature: 'from-[#3f6b46] to-bay-900', wildlife: 'from-[#3f6b46] to-bay-900', other: 'from-bay-700 to-bay-900',
}

/** A place's cover photo. Credits are on the photo credits page and in the place guide. */
export function PlacePhoto({ place, className = '', large, alt }: { place: Place; className?: string; large?: boolean; alt?: string }) {
  const p = place.photo
  if (!p)
    return (
      <div aria-hidden="true" className={`relative grid place-items-center overflow-hidden bg-linear-to-br ${CARD[place.category] ?? CARD.other} ${className}`}>
        <Kolam size={7} className="absolute -right-1/5 -bottom-1/4 h-full text-white/20" />
        <Icon name={KIND[place.category] ?? 'pin'} className="relative size-10 text-white" />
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
