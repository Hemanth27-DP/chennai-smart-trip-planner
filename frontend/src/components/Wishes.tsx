import type { City, Place, Traveller, TripIn } from '../api/client'
import { copy } from '../copy'
import { groupInterests } from '../details'
import { Field } from './ui'

const c = copy.form
type Types = City['interests']
type Props = { v: TripIn; set: (patch: Partial<TripIn>) => void }

const CHIP = 'chip has-checked:border-bay-900 has-checked:bg-bay-900 has-checked:text-white has-disabled:cursor-not-allowed has-disabled:opacity-50 has-focus-visible:outline-3 has-focus-visible:outline-offset-2 has-focus-visible:outline-saffron'
// Written out in full, because Tailwind only finds whole class names
const NO = 'chip has-checked:border-clay has-checked:bg-clay has-checked:text-white has-disabled:cursor-not-allowed has-disabled:opacity-50 has-focus-visible:outline-3 has-focus-visible:outline-offset-2 has-focus-visible:outline-saffron'
const flip = (list: string[], slug: string) => (list.includes(slug) ? list.filter((x) => x !== slug) : [...list, slug])

function Chips({ legend, types, picked, blocked, tone, onFlip, invalid, say }: {
  legend: string; types: Types; picked: string[]; blocked: string[]; tone: string; onFlip: (slug: string) => void; invalid?: boolean; say?: (type: string) => string
}) {
  return (
    <fieldset>
      <legend className="mb-2 font-semibold">{legend}</legend>
      <div className="flex flex-wrap gap-2">
        {types.map((t, n) => (
          <label key={t.slug} className={tone}>
            <input type="checkbox" className="sr-only" checked={picked.includes(t.slug)} disabled={blocked.includes(t.slug)} aria-label={say?.(t.label)}
              aria-invalid={invalid && n === 0 ? true : undefined} onChange={() => onFlip(t.slug)} />
            {t.label}
          </label>
        ))}
      </div>
    </fieldset>
  )
}

export function WhoChooses({ v, set }: Props) {
  const each = v.travellers.length > 0
  const blank = (n: number): Traveller => ({ name: c.traveller(n), interests: n === 1 ? v.interests : [], avoid: [] })
  return (
    <fieldset className="panel p-5 sm:p-7" aria-describedby="together-hint">
      <legend className="float-left w-full font-display text-2xl text-bay-900">{c.together}</legend>
      <p id="together-hint" className="clear-both pt-1 text-muted">{c.togetherHint}</p>
      <div className="mt-3 grid gap-3 sm:grid-cols-2">
        {[c.shared, c.separate].map(([title, text], n) => (
          <label key={title} className="panel flex cursor-pointer gap-3 px-4 py-3 has-checked:border-bay-700 has-checked:bg-bay-100">
            <input type="radio" name="together" className="mt-1 size-5 shrink-0 accent-bay-700" checked={each === !!n}
              onChange={() => set(n ? { travellers: [blank(1), blank(2)] } : { travellers: [], interests: groupInterests(v) })} />
            <span><span className="block font-semibold">{title}</span><span className="block text-base text-muted">{text}</span></span>
          </label>
        ))}
      </div>
    </fieldset>
  )
}

export function TravellerFields({ v, set, types, error }: Props & { types: Types; error?: string }) {
  const change = (n: number, patch: Partial<Traveller>) => set({ travellers: v.travellers.map((t, i) => (i === n ? { ...t, ...patch } : t)) })
  const add = () => {
    let n = v.travellers.length + 1
    while (v.travellers.some((t) => t.name === c.traveller(n))) n++
    set({ travellers: [...v.travellers, { name: c.traveller(n), interests: [], avoid: [] }] })
  }
  return (
    <fieldset className="panel p-5 sm:p-7" aria-describedby="travellers-hint">
      <legend className="float-left w-full font-display text-2xl text-bay-900">{c.travellersTitle}</legend>
      <p id="travellers-hint" className={error ? 'clear-both pt-1 font-semibold text-clay-dark' : 'clear-both pt-1 text-muted'}>{error ?? c.travellersHint}</p>
      <ul className="mt-4 space-y-4">
        {v.travellers.map((t, n) => {
          const name = t.name.trim() || c.traveller(n + 1)
          return (
            <li key={n} className="space-y-4 rounded-xl border border-line p-4">
              <div className="flex flex-wrap items-end justify-between gap-3">
                <Field label={c.travellerName}>{(p) => <input {...p} className="input max-w-64" maxLength={40} autoComplete="off" value={t.name} onChange={(e) => change(n, { name: e.target.value })} />}</Field>
                {v.travellers.length > 2 && <button type="button" className="btn-text" onClick={() => set({ travellers: v.travellers.filter((_, i) => i !== n) })}>{c.removeTraveller(name)}</button>}
              </div>
              <Chips legend={c.likes(name)} types={types} picked={t.interests} blocked={t.avoid} tone={CHIP} invalid={!!error && !t.interests.length}
                onFlip={(s) => change(n, { interests: flip(t.interests, s) })} />
              <Chips legend={c.avoids(name)} types={types} picked={t.avoid} blocked={t.interests} tone={NO} onFlip={(s) => change(n, { avoid: flip(t.avoid, s) })} />
            </li>
          )
        })}
      </ul>
      {v.travellers.length < v.group_size && <button type="button" className="btn-quiet mt-4" onClick={add}>{c.addTraveller}</button>}
    </fieldset>
  )
}

export function AvoidFields({ v, set, types, liked, places }: Props & { types: Types; liked: string[]; places: Place[] }) {
  const each = v.travellers.length > 0
  const out = places.filter((p) => v.avoid_poi_ids.includes(p.id))
  const left = places.filter((p) => liked.includes(p.category) && !v.avoid_poi_ids.includes(p.id)).sort((a, b) => a.name.localeCompare(b.name))
  return (
    <fieldset className="panel p-5 sm:p-7" aria-describedby="avoid-hint">
      <legend className="float-left w-full font-display text-2xl text-bay-900">{c.avoid}</legend>
      <p id="avoid-hint" className="clear-both pt-1 text-muted">{c.avoidHint}</p>
      <div className="mt-4 space-y-5">
        {!each && <Chips legend={c.avoidTypes} say={c.avoidType} types={types} picked={v.avoid_categories} blocked={liked} tone={NO} onFlip={(s) => set({ avoid_categories: flip(v.avoid_categories, s) })} />}
        {(left.length > 0 || out.length > 0) && (
          <div>
            <Field label={c.avoidPlaces}>
              {(p) => (
                <select {...p} className="input sm:max-w-md" value="" disabled={v.avoid_poi_ids.length >= 20}
                  onChange={(e) => set({ avoid_poi_ids: [...v.avoid_poi_ids, Number(e.target.value)], must_see_poi_ids: v.must_see_poi_ids.filter((i) => i !== Number(e.target.value)) })}>
                  <option value="">{c.avoidPick}</option>
                  {left.map((x) => <option key={x.id} value={x.id}>{x.name}</option>)}
                </select>
              )}
            </Field>
            {out.length > 0 && (
              <ul className="mt-2 flex flex-wrap gap-2">
                {out.map((x) => (
                  <li key={x.id}>
                    <button type="button" className="chip" aria-label={c.avoidRemove(x.name)} onClick={() => set({ avoid_poi_ids: v.avoid_poi_ids.filter((i) => i !== x.id) })}>
                      {x.name} <span aria-hidden="true">×</span>
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </div>
        )}
        <fieldset aria-describedby="ride-hint">
          <legend className="font-semibold">{c.ride}</legend>
          <p id="ride-hint" className="mb-2 text-base text-muted">{c.rideHint}</p>
          <div className="flex flex-wrap gap-2">
            {c.rides.map(([value, text]) => (
              <label key={text} className={CHIP}>
                <input type="radio" name="ride" className="sr-only" checked={(v.max_ride_min ?? null) === value} onChange={() => set({ max_ride_min: value })} />
                {text}
              </label>
            ))}
          </div>
        </fieldset>
      </div>
    </fieldset>
  )
}
