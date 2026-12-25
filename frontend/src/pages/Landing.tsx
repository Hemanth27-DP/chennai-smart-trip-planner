import { Link } from 'react-router'
import { Kolam } from '../components/Kolam'
import { copy } from '../copy'

export function Landing() {
  const c = copy.landing
  return (
    <>
      <section className="overflow-hidden bg-bay-900 text-white">
        <div className="mx-auto grid max-w-6xl items-center gap-6 px-4 pt-12 pb-10 sm:px-6 md:grid-cols-[1.15fr_1fr] md:py-16">
          <div>
            <h1 className="text-5xl text-white sm:text-6xl">{c.title}</h1>
            <p className="mt-5 max-w-xl text-xl leading-relaxed text-bay-100">{c.lead}</p>
            <div className="mt-8 flex flex-wrap items-center gap-6">
              <Link to="/plan" className="btn-primary px-7 text-lg">{c.cta}</Link>
              <Link to="/about" className="inline-flex min-h-11 items-center font-semibold underline decoration-saffron decoration-2 underline-offset-4">
                {c.how}
              </Link>
            </div>
          </div>
          <Kolam size={9} className="mx-auto w-full max-w-72 text-saffron md:max-w-none" />
        </div>
      </section>
      <section className="page">
        <h2>{c.stepsTitle}</h2>
        <ol className="mt-6 grid gap-x-10 sm:grid-cols-2">
          {c.steps.map(([title, text]) => (
            <li key={title} className="border-t border-line py-5">
              <h3>{title}</h3>
              <p className="mt-1 text-muted">{text}</p>
            </li>
          ))}
        </ol>
        <div className="mt-8 rounded-lg bg-saffron-100 p-6">
          <h3>{c.honestTitle}</h3>
          <p className="mt-1 max-w-3xl">{c.honest}</p>
        </div>
      </section>
    </>
  )
}
