import type { City } from '../api/client'
import { copy } from '../copy'
import { Field } from './ui'

const c = copy.journey

/** Every state and union territory, with its cities under it. */
export function OriginSelect({ city, value, onChange }: { city: City; value: string; onChange: (origin: string) => void }) {
  const states = [...new Set(city.origins.map((o) => o.state))].sort()
  return (
    <Field label={c.origin}>
      {(p) => (
        <select {...p} name="origin" className="input" value={value} onChange={(e) => onChange(e.target.value)}>
          {states.map((s) => (
            <optgroup key={s} label={s}>
              {city.origins.filter((o) => o.state === s).map((o) => <option key={o.name}>{o.name}</option>)}
            </optgroup>
          ))}
        </select>
      )}
    </Field>
  )
}

export function CitySelect({ cities, value, onChange, label = c.city }: {
  cities: City[]; value: string; onChange: (slug: string) => void; label?: string
}) {
  return (
    <Field label={label}>
      {(p) => (
        <select {...p} name="city" className="input" value={value} onChange={(e) => onChange(e.target.value)}>
          {cities.map((x) => <option key={x.slug} value={x.slug}>{x.name}</option>)}
        </select>
      )}
    </Field>
  )
}
