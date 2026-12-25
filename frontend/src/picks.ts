import { useSyncExternalStore } from 'react'
import type { Place } from './api/client'

/** Places added while browsing, kept until a trip is made or the tab is closed. */
export const MAX_PICKS = 5
const KEY = 'trip-planner-picks'
const listeners = new Set<() => void>()
let picks: Place[] = read()

function read(): Place[] {
  try {
    return JSON.parse(sessionStorage.getItem(KEY) ?? '[]')
  } catch {
    return []
  }
}

function set(next: Place[]) {
  picks = next
  sessionStorage.setItem(KEY, JSON.stringify(next))
  listeners.forEach((f) => f())
}

export const clearPicks = () => set([])
export const togglePick = (p: Place) => {
  if (picks.some((x) => x.id === p.id)) set(picks.filter((x) => x.id !== p.id))
  else if (picks.length < MAX_PICKS) set([...picks, p])
}
export const usePicks = () =>
  useSyncExternalStore(
    (f) => {
      listeners.add(f)
      return () => listeners.delete(f)
    },
    () => picks,
  )

/** Trip details travel to the form in the address, so they survive logging in. */
export function planUrl(details: Record<string, string>, chosen: Place[]) {
  const q = new URLSearchParams(Object.entries(details).filter(([, v]) => v))
  if (chosen.length) {
    q.set('see', chosen.map((p) => p.id).join(','))
    q.set('interests', [...new Set(chosen.map((p) => p.category))].join(','))
  }
  return `/plan${q.size ? `?${q}` : ''}`
}
