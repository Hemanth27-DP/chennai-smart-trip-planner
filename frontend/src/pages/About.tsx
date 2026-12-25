import { copy } from '../copy'

export function About() {
  const c = copy.about
  return (
    <div className="page max-w-3xl">
      <h1>{c.title}</h1>
      <p className="mt-4 text-xl">{c.lead}</p>
      {c.sections.map(([title, points]) => (
        <section key={title} className="mt-10">
          <h2>{title}</h2>
          <ul className="mt-3 list-disc space-y-2 pl-5 marker:text-clay">
            {points.map((p) => <li key={p}>{p}</li>)}
          </ul>
        </section>
      ))}
      <p className="mt-10 border-t border-line pt-5 text-muted">{c.paper}</p>
    </div>
  )
}
