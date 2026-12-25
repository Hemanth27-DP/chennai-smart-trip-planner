import { Link } from 'react-router'
import type { City, Place } from '../api/client'
import { copy } from '../copy'
import { duration, money } from '../format'
import { MAX_PICKS, planUrl, togglePick, usePicks } from '../picks'
import { Icon } from './Icon'
import { PlacePhoto } from './Photo'

const c = copy.places

export function PlaceCard({ place: p, city, onGuide }: { place: Place; city: City; onGuide?: () => void }) {
  const picks = usePicks()
  const on = picks.some((x) => x.id === p.id)
  return (
    <li className="panel flex flex-col overflow-hidden">
      <PlacePhoto place={p} className="aspect-4/3 w-full" />
      <div className="flex grow flex-col p-3 sm:p-4">
        <h3 className="text-base sm:text-lg">{p.name}</h3>
        <p className="text-base text-muted">{city.interests.find((i) => i.slug === p.category)?.label}, {p.area}</p>
        <p className="mt-1 mb-3 text-base">
          {p.entry_fee ? copy.place.fee(money(p.entry_fee)) : copy.place.free}. {c.stay(duration(p.visit_min), duration(p.visit_max))}
        </p>
        <div className="mt-auto space-y-1">
          {onGuide && <button type="button" className="btn-text" aria-label={copy.plan.actionFor(copy.plan.guide, p.name)} onClick={onGuide}>{copy.plan.guide}</button>}
          <button type="button" aria-pressed={on} aria-label={c.addFor(p.name)} disabled={!on && picks.length >= MAX_PICKS}
            className={`${on ? 'btn bg-bay-900 text-white' : 'btn-quiet'} w-full px-3!`} onClick={() => togglePick(p)}>
            <Icon name={on ? 'check' : 'plus'} /> {on ? c.added : c.add}
          </button>
        </div>
      </div>
    </li>
  )
}

/** Follows the reader down the page once something is picked. */
export function PickBar() {
  const picks = usePicks()
  if (!picks.length) return null
  return (
    <div className="sticky bottom-0 z-10 border-t border-line bg-white">
      <div className="mx-auto flex max-w-6xl items-center justify-between gap-4 px-4 py-3 sm:px-6">
        <p role="status" className="min-w-0">
          <span className="font-semibold">{c.picked(picks.length, MAX_PICKS)}</span>
          <span className="block truncate text-base text-muted max-sm:hidden">{picks.map((p) => p.name).join(', ')}</span>
        </p>
        <Link to={planUrl({}, picks)} className="btn-primary shrink-0">{c.planPicked}</Link>
      </div>
    </div>
  )
}
