import { useQuery } from '@tanstack/react-query'
import { type KeyboardEvent, type ReactNode, useId, useState } from 'react'
import { API_BASE, api, type Guide, type Place } from '../api/client'
import { copy } from '../copy'
import { Dialog, ErrorState, Loading } from './ui'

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
    <iframe src={url} title={title} className="aspect-video min-h-52 w-full rounded-md border-0" loading="lazy" allowFullScreen
      referrerPolicy="strict-origin-when-cross-origin" allow="accelerometer; encrypted-media; gyroscope; picture-in-picture" />
  )
}

function Listen({ listen }: { listen: NonNullable<Guide['listen']> }) {
  const [language, setLanguage] = useState(listen.tracks[0]?.language)
  const track = listen.tracks.find((t) => t.language === language)
  if (!track) return <p>{listen.reason}</p>
  return (
    <div className="space-y-4">
      <fieldset className="flex flex-wrap gap-x-6">
        <legend className="font-semibold">{c.language}</legend>
        {listen.tracks.map((t) => (
          <label key={t.language} className="flex min-h-11 cursor-pointer items-center gap-2">
            <input type="radio" name="language" className="size-5 accent-bay-700" checked={t.language === language} onChange={() => setLanguage(t.language)} />
            {t.language_label}
          </label>
        ))}
      </fieldset>
      <audio key={track.url} controls preload="none" className="w-full" src={track.url.startsWith('http') ? track.url : API_BASE + track.url} />
      <details>
        <summary className="link cursor-pointer">{c.script}</summary>
        <p lang={track.language} className="mt-2">{track.script_text}</p>
      </details>
      <Source text={track.script_source} />
    </div>
  )
}

function Body({ guide: g }: { guide: Guide }) {
  const id = useId()
  const [active, setActive] = useState(0)
  const tabs: { label: string; body: ReactNode }[] = [
    { label: c.tabs.photos, body: g.photos.items.length ? (
      <ul className="grid grid-cols-2 gap-3 sm:grid-cols-3">
        {g.photos.items.map((p) => (
          <li key={p.url}>
            <img src={p.url} alt={g.place.name} loading="lazy" className="aspect-4/3 w-full rounded-md bg-line object-cover" />
            <p className="text-sm text-muted">
              {c.photoBy} {p.author_url ? <a className="underline" href={p.author_url} target="_blank" rel="noreferrer">{p.author}</a> : p.author}, {p.source}
            </p>
          </li>
        ))}
      </ul>
    ) : <p>{g.photos.reason}</p> },
    { label: c.tabs.street, body: <Embed url={g.street_view.embed_url} reason={g.street_view.reason} title={c.streetTitle(g.place.name)} /> },
  ]
  if (g.video) tabs.push({ label: c.tabs.video, body: <Embed url={g.video.embed_url} reason={g.video.reason} title={c.videoTitle(g.place.name)} /> })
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
      <div role="tablist" aria-label={c.title} onKeyDown={onKey} className="mt-5 flex gap-6 overflow-x-auto border-b border-line">
        {tabs.map(({ label }, i) => (
          <button key={label} type="button" role="tab" id={`${id}-tab-${i}`} aria-selected={i === active} aria-controls={`${id}-panel`}
            tabIndex={i === active ? 0 : -1} onClick={() => setActive(i)}
            className={`min-h-11 border-b-3 px-1 font-semibold ${i === active ? 'border-clay text-bay-900' : 'border-transparent text-muted hover:text-ink'}`}>
            {label}
          </button>
        ))}
      </div>
      <div role="tabpanel" id={`${id}-panel`} aria-labelledby={`${id}-tab-${active}`} tabIndex={0} className="min-h-40 pt-5">
        {tabs[active].body}
      </div>
    </>
  )
}
