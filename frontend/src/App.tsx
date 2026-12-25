import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { type ReactNode, useEffect, useRef } from 'react'
import { Link, Navigate, NavLink, Route, Routes, useLocation } from 'react-router'
import { api } from './api/client'
import { signOut, useSession } from './auth'
import { Logo } from './components/Logo'
import { copy } from './copy'
import { About } from './pages/About'
import { AuthPage } from './pages/AuthPage'
import { BookingPage } from './pages/BookingPage'
import { ConfirmPage } from './pages/ConfirmPage'
import { Credits } from './pages/Credits'
import { FeedbackPage } from './pages/FeedbackPage'
import { Landing } from './pages/Landing'
import { Method } from './pages/Method'
import { MyTrips } from './pages/MyTrips'
import { PlacesPage } from './pages/PlacesPage'
import { PlanPage } from './pages/PlanPage'
import { TripFormPage } from './pages/TripFormPage'
import { TripPage } from './pages/TripPage'

function RequireAuth({ children }: { children: ReactNode }) {
  const session = useSession()
  const { pathname, search } = useLocation()
  return session ? children : <Navigate to="/login" replace state={{ from: pathname + search }} />
}

function Reminders() {
  const qc = useQueryClient()
  const { data } = useQuery({ queryKey: ['reminders'], queryFn: api.reminders })
  const dismiss = useMutation({
    mutationFn: api.dismiss,
    onSuccess: () => qc.invalidateQueries({ queryKey: ['reminders'] }),
  })
  if (!data?.length) return null
  return (
    <aside aria-label={copy.reminders.label} className="bg-saffron-100">
      <ul className="mx-auto max-w-6xl px-4 sm:px-6">
        {data.map((r) => (
          <li key={r.id} className="flex flex-wrap items-center gap-x-5 border-b border-saffron/40 py-1 last:border-0">
            <span className="grow font-semibold">{r.message}</span>
            <Link className="btn-text" to={`/trips/${r.trip_id}/booking`}>{copy.reminders.open}</Link>
            <button type="button" className="btn-text" disabled={dismiss.isPending} onClick={() => dismiss.mutate(r.id)}>
              {copy.reminders.dismiss}
            </button>
          </li>
        ))}
      </ul>
    </aside>
  )
}

function Header() {
  const session = useSession()
  const qc = useQueryClient()
  const item = ({ isActive }: { isActive: boolean }) =>
    `inline-flex min-h-11 items-center font-semibold underline-offset-8 decoration-2 decoration-clay hover:underline ${isActive ? 'underline' : ''}`
  return (
    <header className="border-b border-line bg-white text-bay-900">
      <div className="mx-auto flex max-w-6xl flex-wrap items-center gap-x-6 px-4 py-2 sm:px-6">
        <Link to="/" className="mr-auto inline-flex min-h-11 items-center gap-2 font-display text-xl">
          <Logo />
          {copy.app.name}
        </Link>
        <nav aria-label={copy.app.menu} className="flex flex-wrap items-center gap-x-5">
          <NavLink to="/places" className={item}>{copy.nav.places}</NavLink>
          <NavLink to="/method" className={item}>{copy.nav.method}</NavLink>
          {session ? (
            <>
              <NavLink to="/trips" end className={item}>{copy.nav.myTrips}</NavLink>
              <button
                type="button"
                className={item({ isActive: false })}
                onClick={() => {
                  signOut()
                  qc.clear()
                }}
              >
                {copy.nav.logOut}
              </button>
            </>
          ) : (
            <NavLink to="/login" className={item}>{copy.nav.logIn}</NavLink>
          )}
        </nav>
      </div>
    </header>
  )
}

/** Move focus and scroll to the top when the page changes, as a full page load would. */
function useRouteFocus() {
  const { pathname } = useLocation()
  const main = useRef<HTMLElement>(null)
  const first = useRef(true)
  useEffect(() => {
    if (first.current) {
      first.current = false
      return
    }
    window.scrollTo(0, 0)
    main.current?.focus({ preventScroll: true })
  }, [pathname])
  return main
}

export function App() {
  const session = useSession()
  const main = useRouteFocus()
  const guard = (el: ReactNode) => <RequireAuth>{el}</RequireAuth>
  return (
    <div className="flex min-h-dvh flex-col">
      <a href="#main" className="sr-only focus:not-sr-only focus:absolute focus:z-50 focus:bg-white focus:p-3">{copy.app.skip}</a>
      <Header />
      {session && <Reminders />}
      <main id="main" ref={main} tabIndex={-1} className="grow outline-none focus-visible:shadow-none">
        <Routes>
          <Route path="/" element={<Landing />} />
          <Route path="/about" element={<About />} />
          <Route path="/method" element={<Method />} />
          <Route path="/places" element={<PlacesPage />} />
          <Route path="/credits" element={<Credits />} />
          <Route path="/login" element={<AuthPage key="login" mode="login" />} />
          <Route path="/signup" element={<AuthPage key="signup" mode="signup" />} />
          <Route path="/plan" element={guard(<TripFormPage key="new" />)} />
          <Route path="/feedback" element={guard(<FeedbackPage />)} />
          <Route path="/trips" element={guard(<MyTrips />)} />
          <Route path="/trips/:id" element={guard(<TripPage />)} />
          <Route path="/trips/:id/edit" element={guard(<TripFormPage key="edit" />)} />
          <Route path="/trips/:id/booking" element={guard(<BookingPage />)} />
          <Route path="/plans/:id" element={guard(<PlanPage />)} />
          <Route path="/plans/:id/confirm" element={guard(<ConfirmPage />)} />
          <Route
            path="*"
            element={
              <div className="page min-h-96">
                <h1>{copy.errors.notFoundTitle}</h1>
                <p className="mt-3">{copy.errors.notFound}</p>
                <Link className="btn-primary mt-6" to="/">{copy.errors.home}</Link>
              </div>
            }
          />
        </Routes>
      </main>
      <footer className="bg-bay-900 text-bay-100">
        <div className="mx-auto grid max-w-6xl gap-x-12 gap-y-6 px-4 py-10 sm:px-6 md:grid-cols-[1fr_auto]">
          <div className="max-w-2xl">
            <p className="font-display text-xl text-white">{copy.app.name}</p>
            <p className="mt-2 text-base">{copy.footer.note}</p>
          </div>
          <nav aria-label={copy.footer.links} className="flex flex-wrap gap-x-8 md:flex-col">
            {[['/about', copy.nav.about], ['/method', copy.nav.method], ['/feedback', copy.footer.feedback], ['/credits', copy.footer.credits]].map(([to, label]) => (
              <Link key={to} to={to} className="inline-flex min-h-11 items-center font-semibold underline decoration-saffron decoration-2 underline-offset-4">{label}</Link>
            ))}
          </nav>
        </div>
      </footer>
    </div>
  )
}
