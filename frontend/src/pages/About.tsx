import { PageHead } from '../components/PageHead'
import { copy } from '../copy'

export function About() {
  const c = copy.about
  return (
    <>
      <PageHead title={c.title} width="max-w-3xl"><p>{c.lead}</p></PageHead>
      <div className="page max-w-3xl">
        {c.sections.map(([title, points]) => (
          <section key={title} className="mb-10">
            <h2>{title}</h2>
            <ul className="mt-3 list-disc space-y-2 pl-5 marker:text-clay">
              {points.map((p) => <li key={p}>{p}</li>)}
            </ul>
          </section>
        ))}
        <p className="mt-10 border-t border-line pt-5 text-muted">{c.paper}</p>
      </div>
    </>
  )
}
