import { useSyncExternalStore } from 'react'
import type { Place } from './api/client'

/** Places added while browsing one city, kept until a trip is made or the tab is closed. Adding a place in another city
 *  starts a new list, because a trip has one destination. */
export const MAX_PICKS = 5
type Picks = { city: string; places: Place[] }
const KEY = 'trip-planner-picks-2'
const NONE: Place[] = []
const listeners = new Set<() => void>()
let picks: Picks = read()

function read(): Picks {
  try {
    return JSON.parse(sessionStorage.getItem(KEY) ?? 'null') ?? { city: '', places: NONE }
  } catch {
    return { city: '', places: NONE }
  }
}

function set(next: Picks) {
  picks = next
  sessionStorage.setItem(KEY, JSON.stringify(next))
  listeners.forEach((f) => f())
}

export const clearPicks = () => set({ city: '', places: NONE })
export const togglePick = (city: string, p: Place) => {
  const now = picks.city === city ? picks.places : NONE
  if (now.some((x) => x.id === p.id)) set({ city, places: now.filter((x) => x.id !== p.id) })
  else if (now.length < MAX_PICKS) set({ city, places: [...now, p] })
}
export const usePicks = (city: string) => {
  const now = useSyncExternalStore(
    (f) => {
      listeners.add(f)
      return () => listeners.delete(f)
    },
    () => picks,
  )
  return now.city === city ? now.places : NONE
}

/** Trip details travel to the form in the address, so they survive logging in. */
export function planUrl(details: Record<string, string>, chosen: Place[]) {
  const q = new URLSearchParams(Object.entries(details).filter(([, v]) => v))
  if (chosen.length) {
    q.set('see', chosen.map((p) => p.id).join(','))
    q.set('interests', [...new Set(chosen.map((p) => p.category))].join(','))
  }
  return `/plan${q.size ? `?${q}` : ''}`
}
