import { useEffect, useRef, useState } from 'react'
import { type Clip, mediaUrl, type Place } from '../api/client'
import { copy } from '../copy'
import { Icon } from './Icon'
import { PlacePhoto } from './Photo'
import { Dialog } from './ui'

const c = copy.clip
const YOUTUBE = 'https://www.youtube-nocookie.com'
const still = () => matchMedia('(prefers-reduced-motion: reduce)').matches

/** Plays silently in a loop like a GIF, with a button for the sound. Falls back to the photo when the video can't play. */
export function ClipPlayer({ place, clip, start }: { place: Place; clip: Clip; start?: boolean }) {
  const [playing, setPlaying] = useState(start || !still())
  const [sound, setSound] = useState(false)
  const [failed, setFailed] = useState(false)
  const frame = useRef<HTMLIFrameElement>(null)
  const video = useRef<HTMLVideoElement>(null)
  const youtube = clip.kind === 'youtube'

  // YouTube's player answers once we say we're listening. No answer, or an error, means it can't play here.
  useEffect(() => {
    if (!youtube || !playing || failed) return
    let answered = false
    const onMessage = (e: MessageEvent) => {
      if (e.origin !== YOUTUBE || e.source !== frame.current?.contentWindow || typeof e.data !== 'string') return
      answered = true
      try {
        if (JSON.parse(e.data).event === 'onError') setFailed(true)
      } catch { /* not a player message */ }
    }
    window.addEventListener('message', onMessage)
    const hello = setInterval(() => {
      if (!answered) frame.current?.contentWindow?.postMessage(JSON.stringify({ event: 'listening', id: 1 }), YOUTUBE)
    }, 300)
    const giveUp = setTimeout(() => !answered && setFailed(true), 10_000)
    return () => {
      window.removeEventListener('message', onMessage)
      clearInterval(hello)
      clearTimeout(giveUp)
    }
  }, [youtube, playing, failed])

  const toggle = () => {
    const on = !sound
    setSound(on)
    if (video.current) video.current.muted = !on
    const say = (func: string, args: unknown[] = []) =>
      frame.current?.contentWindow?.postMessage(JSON.stringify({ event: 'command', func, args }), YOUTUBE)
    say(on ? 'unMute' : 'mute')
    if (on) say('setVolume', [80])
  }
  const query = `autoplay=1&mute=1&loop=1&playlist=${clip.src}&playsinline=1&rel=0&enablejsapi=1&origin=${encodeURIComponent(location.origin)}`
  return (
    <div>
      <div className="relative aspect-video min-h-52 w-full overflow-hidden rounded-2xl bg-bay-900">
        {!playing || failed ? (
          <>
            <PlacePhoto place={place} large className="size-full" />
            {!failed && (
              <button type="button" className="btn-primary absolute inset-0 m-auto h-fit w-fit" onClick={() => setPlaying(true)}>
                <Icon name="play" /> {c.play}
              </button>
            )}
          </>
        ) : youtube ? (
          <iframe ref={frame} src={`${YOUTUBE}/embed/${clip.src}?${query}`} title={c.title(place.name)} className="size-full border-0" allowFullScreen
            referrerPolicy="strict-origin-when-cross-origin" allow="autoplay; encrypted-media; picture-in-picture" />
        ) : (
          <video ref={video} src={mediaUrl(clip.src)} aria-label={c.title(place.name)} className="size-full object-cover" autoPlay muted loop playsInline controls
            poster={place.photo ? mediaUrl(place.photo.url) : undefined} onVolumeChange={(e) => setSound(!e.currentTarget.muted)} onError={() => setFailed(true)} />
        )}
      </div>
      <div className="mt-2 flex flex-wrap items-center gap-x-5 gap-y-1">
        {failed ? <p role="status">{c.failed}</p> : playing && (
          <button type="button" className="btn-quiet" onClick={toggle}>
            <Icon name={sound ? 'sound' : 'mute'} /> {sound ? c.soundOff : c.soundOn}
          </button>
        )}
        <p className="text-base text-muted">
          {clip.author && <>{c.by(clip.author)}, </>}
          <a className="link" href={clip.source_url} target="_blank" rel="noreferrer">{youtube ? c.youtube : clip.source}</a>
          {clip.licence && <>, {clip.licence_url ? <a className="link" href={clip.licence_url} target="_blank" rel="noreferrer">{clip.licence}</a> : clip.licence}</>}
        </p>
      </div>
    </div>
  )
}

export function ClipDialog({ place, onClose }: { place: Place; onClose: () => void }) {
  return (
    <Dialog wide title={place.name} onClose={onClose}>
      {place.clip && <ClipPlayer place={place} clip={place.clip} />}
    </Dialog>
  )
}

/** One large clip with the others underneath. Nothing is loaded from YouTube until this part of the page is on screen. */
export function ClipReel({ places }: { places: Place[] }) {
  const [at, setAt] = useState(0)
  const [seen, setSeen] = useState(false)
  const [chosen, setChosen] = useState(false)
  const box = useRef<HTMLDivElement>(null)
  useEffect(() => {
    const watcher = new IntersectionObserver(([e]) => e.isIntersecting && setSeen(true), { threshold: 0.4 })
    watcher.observe(box.current!)
    return () => watcher.disconnect()
  }, [])
  const place = places[at] ?? places[0]
  return (
    <div ref={box} className={places.length > 1 ? 'grid items-start gap-5 lg:grid-cols-[2fr_1fr]' : 'max-w-4xl'}>
      <div>
        {seen ? <ClipPlayer key={place.id} place={place} clip={place.clip!} start={chosen} /> : <PlacePhoto place={place} className="aspect-video w-full rounded-2xl" large />}
      </div>
      {places.length > 1 && <ul className="grid grid-cols-2 gap-3 lg:grid-cols-1">
        {places.map((p, i) => (
          <li key={p.id}>
            <button type="button" aria-pressed={i === at} onClick={() => { setAt(i); setChosen(true) }}
              className={`flex w-full items-center gap-3 rounded-xl border-2 bg-white p-2 text-left font-semibold ${i === at ? 'border-bay-700 bg-bay-100' : 'border-line hover:border-bay-700'}`}>
              <PlacePhoto place={p} alt="" className="h-14 w-16 shrink-0 rounded-lg sm:h-16 sm:w-24" />
              <span className="min-w-0 leading-snug">{p.name}</span>
            </button>
          </li>
        ))}
      </ul>}
    </div>
  )
}
