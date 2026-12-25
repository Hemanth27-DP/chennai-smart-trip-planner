import { useState } from 'react'
import { Link } from 'react-router'
import type { City, Place } from '../api/client'
import { copy } from '../copy'
import { duration, money } from '../format'
import { MAX_PICKS, planUrl, togglePick, usePicks } from '../picks'
import { ClipDialog } from './Clip'
import { Icon } from './Icon'
import { PlacePhoto } from './Photo'

const c = copy.places

export function PlaceCard({ place: p, city, onGuide }: { place: Place; city: City; onGuide?: () => void }) {
  const picks = usePicks(city.slug)
  const [clip, setClip] = useState(false)
  const on = picks.some((x) => x.id === p.id)
  return (
    <li className="panel flex flex-col overflow-hidden">
      <div className="relative">
        <PlacePhoto place={p} className="aspect-4/3 w-full" />
        {p.clip && (
          <button type="button" aria-label={copy.plan.actionFor(copy.clip.watch, p.name)} onClick={() => setClip(true)}
            className="absolute right-2 bottom-2 inline-flex min-h-11 items-center gap-1.5 rounded-full bg-bay-900/85 px-3 font-semibold text-white hover:bg-bay-900">
            <Icon name="play" /> <span className="max-sm:sr-only">{copy.clip.watch}</span>
          </button>
        )}
      </div>
      {clip && <ClipDialog place={p} onClose={() => setClip(false)} />}
      <div className="flex grow flex-col p-3 sm:p-4">
        <h3 className="text-base sm:text-lg">{p.name}</h3>
        <p className="text-base text-muted">{city.interests.find((i) => i.slug === p.category)?.label}, {p.area}</p>
        <p className="mt-1 mb-3 text-base">
          {p.entry_fee ? copy.place.fee(money(p.entry_fee)) : copy.place.free}. {c.stay(duration(p.visit_min), duration(p.visit_max))}
        </p>
        <div className="mt-auto space-y-1">
          {onGuide && <button type="button" className="btn-text" aria-label={copy.plan.actionFor(copy.plan.guide, p.name)} onClick={onGuide}>{copy.plan.guide}</button>}
          <button type="button" aria-pressed={on} aria-label={c.addFor(p.name)} disabled={!on && picks.length >= MAX_PICKS}
            className={`${on ? 'btn bg-bay-900 text-white' : 'btn-quiet'} w-full px-3!`} onClick={() => togglePick(city.slug, p)}>
            <Icon name={on ? 'check' : 'plus'} /> {on ? c.added : c.add}
          </button>
        </div>
      </div>
    </li>
  )
}

/** Follows the reader down the page once something is picked. */
export function PickBar({ city }: { city: string }) {
  const picks = usePicks(city)
  if (!picks.length) return null
  return (
    <div className="pointer-events-none sticky bottom-4 z-10 px-4 pb-4">
      <div className="pointer-events-auto mx-auto flex w-fit max-w-full items-center gap-5 rounded-full bg-bay-900 py-2 pr-2 pl-6 text-white shadow-xl shadow-bay-900/40">
        <p role="status" className="min-w-0 leading-tight">
          <span className="font-semibold whitespace-nowrap">{c.picked(picks.length, MAX_PICKS)}</span>
          <span className="block max-w-md truncate text-base text-bay-100 max-sm:hidden">{picks.map((p) => p.name).join(', ')}</span>
        </p>
        <Link to={planUrl({ city }, picks)} className="btn-primary shrink-0">{c.planPicked}</Link>
      </div>
    </div>
  )
}
