import { useQuery } from '@tanstack/react-query'
import { Link } from 'react-router'
import { api } from '../api/client'
import { PageHead } from '../components/PageHead'
import { Sample } from '../components/ui'
import { copy } from '../copy'
import { tierRange } from '../details'

export function About() {
  const c = copy.about
  const meta = useQuery({ queryKey: ['meta'], queryFn: api.meta })
  return (
    <>
      <PageHead title={c.title} width="max-w-3xl"><p>{c.lead}</p></PageHead>
      <div className="page max-w-3xl">
        {meta.data && (
          <section className="mb-10">
            <h2>{c.tiersTitle}</h2>
            <p className="mt-3">{c.tiersLead} <Sample /></p>
            <table className="mt-4 w-full border-collapse text-left">
              <thead><tr>{c.tierColumns.map((t) => <th key={t} scope="col" className="border-b-2 border-bay-700 py-2 pr-4">{t}</th>)}</tr></thead>
              <tbody>
                {meta.data.hotel_tiers.map((t) => (
                  <tr key={t.slug} className="border-b border-line align-top">
                    <th scope="row" className="py-2 pr-4">{t.label}</th>
                    <td className="py-2 pr-4">{tierRange(t)}</td>
                    <td className="py-2">{t.about}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </section>
        )}
        {c.sections.map(([title, points]) => (
          <section key={title} className="mb-10">
            <h2>{title}</h2>
            <ul className="mt-3 list-disc space-y-2 pl-5 marker:text-clay">
              {points.map((p) => <li key={p}>{p}</li>)}
            </ul>
          </section>
        ))}
        <Link className="btn-quiet" to="/method">{c.methodLink}</Link>
        <p className="mt-10 border-t border-line pt-5">{c.credits}</p>
      </div>
    </>
  )
}
