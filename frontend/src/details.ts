import type { City, HotelTier, TripIn } from './api/client'
import { copy } from './copy'
import { money } from './format'

/** Keep the starting city when the new destination has it too. */
export const originFor = (city: City, wanted: string | null) =>
  (city.origins.find((o) => o.name === wanted) ?? city.origins.find((o) => o.name === 'Bengaluru') ?? city.origins[0]).name

/** A hotel class as a price range for one room for one night. */
export function tierRange({ price_from: from, price_below: below }: HotelTier) {
  if (below === null) return copy.form.tierFrom(money(from))
  return from ? copy.form.tierBetween(money(from), money(below - 1)) : copy.form.tierBelow(money(below))
}

/** Everything someone likes and nobody avoids. The server works this out in the same way. */
export function groupInterests(v: TripIn): string[] {
  const no = new Set([...v.avoid_categories, ...v.travellers.flatMap((t) => t.avoid)])
  return [...new Set(v.travellers.flatMap((t) => t.interests))].filter((i) => !no.has(i))
}
