import { useSyncExternalStore } from 'react'

export type Session = { token: string; name: string }
const KEY = 'trip-planner-session'
const listeners = new Set<() => void>()
let session: Session | null = read()

function read(): Session | null {
  try {
    return JSON.parse(localStorage.getItem(KEY) ?? 'null')
  } catch {
    return null
  }
}

function set(next: Session | null) {
  session = next
  if (next) localStorage.setItem(KEY, JSON.stringify(next))
  else localStorage.removeItem(KEY)
  listeners.forEach((f) => f())
}

window.addEventListener('storage', (e) => {
  if (e.key !== KEY) return
  session = read()
  listeners.forEach((f) => f())
})

export const getToken = () => session?.token
export const signIn = (token: string, name: string) => set({ token, name })
export const signOut = () => set(null)
export const useSession = () =>
  useSyncExternalStore(
    (f) => {
      listeners.add(f)
      return () => listeners.delete(f)
    },
    () => session,
  )
