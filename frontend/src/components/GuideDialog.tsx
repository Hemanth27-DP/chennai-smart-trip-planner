import { useQuery } from '@tanstack/react-query'
import { type KeyboardEvent, type ReactNode, useId, useState } from 'react'
import { api, type Guide, mediaUrl, type Place } from '../api/client'
import { copy } from '../copy'
import { clock, duration, money } from '../format'
import { Credit, Dialog, ErrorState, Loading } from './ui'

const c = copy.guide

export function GuideDialog({ place, onClose }: { place: Place; onClose: () => void }) {
  const guide = useQuery({ queryKey: ['guide', place.id], queryFn: () => api.guide(place.id), staleTime: 0 })
  return (
    <Dialog wide title={place.name} onClose={onClose}>
      {guide.error ? (
        <ErrorState error={guide.error} retry={() => void guide.refetch()} />
      ) : guide.data ? (
        <Body guide={guide.data} />
      ) : (
        <Loading rows={2} />
      )}
    </Dialog>
  )
}

function Source({ text }: { text: string }) {
  const url = text.match(/https:\/\/\S+/)?.[0]
  const words = url ? text.replace(url, '').replace(/[\s,:(]+\)?$/, '') : text
  return (
    <p className="text-base text-muted">
      {c.source}: {url ? <a className="link" href={url} target="_blank" rel="noreferrer">{words || url}</a> : words}
    </p>
  )
}

function Embed({ url, title, reason }: { url: string | null; title: string; reason: string | null }) {
  if (!url) return <p>{reason}</p>
  return (
    <iframe src={url} title={title} className="aspect-video min-h-52 w-full rounded-xl border-0" loading="lazy" allowFullScreen
      referrerPolicy="strict-origin-when-cross-origin" allow="accelerometer; encrypted-media; gyroscope; picture-in-picture" />
  )
}

function Listen({ listen }: { listen: NonNullable<Guide['listen']> }) {
  const [language, setLanguage] = useState(listen.tracks[0]?.language)
  const track = listen.tracks.find((t) => t.language === language)
  if (!track) return null
  return (
    <div className="space-y-4">
      <h3>{c.audioTitle}</h3>
      <fieldset className="flex flex-wrap gap-x-6">
        <legend className="font-semibold">{c.language}</legend>
        {listen.tracks.map((t) => (
          <label key={t.language} className="flex min-h-11 cursor-pointer items-center gap-2">
            <input type="radio" name="language" className="size-5 accent-bay-700" checked={t.language === language} onChange={() => setLanguage(t.language)} />
            {t.language_label}
          </label>
        ))}
      </fieldset>
      <audio key={track.url} controls preload="none" className="w-full" src={mediaUrl(track.url)} />
      <p className="text-base text-muted">{c.audioNote}</p>
      <details>
        <summary className="link cursor-pointer">{c.script}</summary>
        <p lang={track.language} className="mt-2">{track.script_text}</p>
      </details>
      <Source text={track.script_source} />
    </div>
  )
}

/** One line for every run of days with the same hours. */
function hours(week: Guide['opening_hours']): string[] {
  const days = Object.keys(c.week)
  const text = (d: string) => (week[d] ?? []).map(([a, b]) => `${clock(a)} – ${clock(b)}`).join(', ') || c.closed
  const runs: { from: string; to: string; text: string }[] = []
  for (const d of days) {
    const last = runs.at(-1)
    if (last?.text === text(d)) last.to = d
    else runs.push({ from: d, to: d, text: text(d) })
  }
  return runs.map((r) => `${runs.length === 1 ? c.everyDay : r.from === r.to ? c.week[r.from] : `${c.week[r.from]} – ${c.week[r.to]}`}: ${r.text}`)
}

function Body({ guide: g }: { guide: Guide }) {
  const id = useId()
  const [active, setActive] = useState(0)
  const tabs: { label: string; body: ReactNode }[] = [
    { label: c.tabs.photos, body: g.photos.items.length ? (
      <ul className="grid gap-4 sm:grid-cols-2">
        {g.photos.items.map((p) => (
          <li key={p.url}>
            <img src={mediaUrl(p.url)} alt={p.caption ?? g.place.name} loading="lazy" className="aspect-4/3 w-full rounded-xl bg-bay-100 object-cover" />
            {p.caption && <p className="mt-2 text-base leading-snug font-semibold">{p.caption}</p>}
            <Credit photo={p} />
          </li>
        ))}
      </ul>
    ) : <p>{g.photos.reason}</p> },
  ]
  if (g.street_view) tabs.push({ label: c.tabs.street, body: <Embed url={g.street_view.embed_url} reason={g.street_view.reason} title={c.streetTitle(g.place.name)} /> })
  if (g.video) tabs.push({ label: c.tabs.video, body: (
    <>
      <Embed url={g.video.embed_url} reason={g.video.reason} title={c.videoTitle(g.place.name)} />
      <p className="mt-2 text-base text-muted">{c.videoNote}</p>
    </>
  ) })
  if (g.listen) tabs.push({ label: c.tabs.listen, body: <Listen listen={g.listen} /> })

  const onKey = (e: KeyboardEvent) => {
    const step = { ArrowRight: 1, ArrowLeft: -1 }[e.key]
    if (!step) return
    const next = (active + step + tabs.length) % tabs.length
    setActive(next)
    document.getElementById(`${id}-tab-${next}`)?.focus()
  }
  return (
    <>
      {g.description ? (
        <>
          <p>{g.description}</p>
          {g.description_source && <Source text={g.description_source} />}
        </>
      ) : (
        <p className="text-muted">{c.noDescription}</p>
      )}
      <dl className="mt-4 grid gap-x-8 gap-y-3 rounded-xl bg-white p-4 sm:grid-cols-3">
        <div><dt className="font-semibold">{c.hours}</dt>{hours(g.opening_hours).map((h) => <dd key={h}>{h}</dd>)}</div>
        <div><dt className="font-semibold">{c.fee}</dt><dd>{g.place.entry_fee ? copy.plan.perPerson(money(g.place.entry_fee)) : copy.place.free}</dd></div>
        <div><dt className="font-semibold">{c.time}</dt><dd>{duration(g.place.visit_min)} – {duration(g.place.visit_max)}</dd></div>
      </dl>
      <p className="mt-1 text-base text-muted">{copy.plan.unverified}</p>
      {tabs.length > 1 && <div role="tablist" aria-label={c.title} onKeyDown={onKey} className="mt-5 flex gap-6 overflow-x-auto border-b border-line">
        {tabs.map(({ label }, i) => (
          <button key={label} type="button" role="tab" id={`${id}-tab-${i}`} aria-selected={i === active} aria-controls={`${id}-panel`}
            tabIndex={i === active ? 0 : -1} onClick={() => setActive(i)}
            className={`min-h-11 border-b-3 px-1 font-semibold ${i === active ? 'border-clay text-bay-900' : 'border-transparent text-muted hover:text-ink'}`}>
            {label}
          </button>
        ))}
      </div>}
      <div {...(tabs.length > 1 && { role: 'tabpanel', 'aria-labelledby': `${id}-tab-${active}`, tabIndex: 0 })} id={`${id}-panel`} className="min-h-40 pt-5">
        {tabs[active].body}
      </div>
    </>
  )
}
